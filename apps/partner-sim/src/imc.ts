import { createHash, randomUUID } from 'node:crypto';
import type { Server } from 'node:http';
import type { components } from '@eg-aa/contracts/imc';
import {
  createJsonServer,
  HttpError,
  isValidDate,
  route,
  sleep,
  type Ctx,
  type Reply,
} from './http.ts';
import { settle, type Rule, type Settlement, type SettlementPosition } from './settlement.ts';

type Schemas = components['schemas'];
type Position = Schemas['Position'];
type Market = Schemas['Market'];

/**
 * Fault modes of a platform, switchable at runtime (POST /sim/mode):
 * - none: behaves normally
 * - flaky: the first two attempts of every position request answer 503 (tests retries and the
 *   Idempotency-Key)
 * - lost-answer: a position request is carried out, but its first answer is lost: 504, as from a
 *   gateway that gave up waiting. The caller cannot tell whether the change happened; a retry with
 *   the same Idempotency-Key must get the stored position, not a second one (threat P4)
 * - down: every request answers 503
 * - slow: every request waits 15 s (longer than eg-aa's client timeout)
 * - reject: new positions are refused with 403 ENERGY_COMMUNITY_NOT_ACTIVE
 * - reserve-outage: the reserve plant delivers nothing at settlement
 */
export const FAULT_MODES = [
  'none',
  'flaky',
  'lost-answer',
  'down',
  'slow',
  'reject',
  'reserve-outage',
] as const;
export type FaultMode = (typeof FAULT_MODES)[number];

/** Positions of the simulated communities eg-sim-1 to eg-sim-3 per scenario (kWh). */
export const SCENARIOS = {
  balanced: [
    { type: 'OFFER', kwh: 600, price: 0.06 },
    { type: 'DEMAND', kwh: 400 },
    { type: 'DEMAND', kwh: 200 },
  ],
  undersupply: [
    { type: 'OFFER', kwh: 200, price: 0.07 },
    { type: 'DEMAND', kwh: 900 },
    { type: 'DEMAND', kwh: 700 },
  ],
  oversupply: [
    { type: 'OFFER', kwh: 1500, price: 0.09 },
    { type: 'OFFER', kwh: 900, price: 0.05 },
    { type: 'DEMAND', kwh: 300 },
  ],
  'no-demand': [
    { type: 'OFFER', kwh: 500, price: 0.06 },
    { type: 'OFFER', kwh: 300 },
    { type: 'OFFER', kwh: 200, price: 0.08 },
  ],
  'no-offers': [
    { type: 'DEMAND', kwh: 500 },
    { type: 'DEMAND', kwh: 300 },
    { type: 'DEMAND', kwh: 200 },
  ],
  empty: [],
} as const satisfies Record<
  string,
  readonly { type: 'OFFER' | 'DEMAND'; kwh: number; price?: number }[]
>;
export type Scenario = keyof typeof SCENARIOS;

export interface Community {
  id: string;
  code: string;
  name: string;
  apiKey: string;
}

export interface PlatformOptions {
  name: string;
  rule: Rule;
  prices: { buy: number; sell: number; reserve: number };
  mode?: FaultMode;
  adminToken: string;
  /** the community under test (eg-aa); the simulated ones are added automatically */
  community: { code: string; apiKey: string };
  now?: () => Temporal.Instant;
}

interface PositionRecord extends Position {
  quantityWh: number;
}

interface MarketRecord {
  market: Market;
  scenario: Scenario;
  settlement?: Settlement;
}

interface IdempotentReply {
  fingerprint: string;
  reply: Reply;
}

export interface Platform {
  server: Server;
  state: {
    mode: FaultMode;
    markets: Map<string, MarketRecord>;
    positions: PositionRecord[];
  };
}

const errorReply = (error: HttpError, ctx: Ctx): Reply => ({
  status: error.status,
  body: {
    code: error.code === 'NOT_FOUND' ? 'VALIDATION_FAILED' : error.code,
    message: error.message,
    requestId: ctx.requestId,
  },
  headers: { 'Api-Version': '0.3.1' },
});

const toWh = (kwh: number) => Math.round(kwh * 1000);

function validQuantity(value: unknown): value is number {
  return (
    typeof value === 'number' &&
    Number.isFinite(value) &&
    value > 0 &&
    value <= 1_000_000 &&
    Math.abs(value * 1000 - Math.round(value * 1000)) < 1e-6
  );
}

function stableId(prefix: string, ...parts: string[]) {
  return `${prefix}-${createHash('sha1').update(parts.join('|')).digest('hex').slice(0, 12)}`;
}

export function createPlatform(options: PlatformOptions): Platform {
  const now = options.now ?? (() => Temporal.Now.instant());
  const communities: Community[] = [
    {
      id: stableId('ec', options.name, options.community.code),
      code: options.community.code,
      name: options.community.code,
      apiKey: options.community.apiKey,
    },
    ...[1, 2, 3].map((n) => ({
      id: stableId('ec', options.name, `eg-sim-${n}`),
      code: `eg-sim-${n}`,
      name: `Simulated community ${n}`,
      apiKey: randomUUID(),
    })),
  ];
  const state: Platform['state'] = {
    mode: options.mode ?? 'none',
    markets: new Map(),
    positions: [],
  };
  const idempotency = new Map<string, IdempotentReply>();
  const attempts = new Map<string, number>();
  const lostAnswers = new Set<string>();

  type Caller = { role: 'ADMIN' } | { role: 'ENERGY_COMMUNITY'; community: Community };

  function caller(ctx: Ctx): Caller {
    const key = ctx.headers['x-api-key'];
    if (typeof key === 'string') {
      const community = communities.find((c) => c.apiKey === key);
      if (!community) throw new HttpError(401, 'UNAUTHORIZED', 'unknown API key');
      return { role: 'ENERGY_COMMUNITY', community };
    }
    const auth = ctx.headers.authorization;
    if (auth === `Bearer ${options.adminToken}`) return { role: 'ADMIN' };
    throw new HttpError(401, 'UNAUTHORIZED', 'missing or invalid credentials');
  }

  function communityCaller(ctx: Ctx): Community {
    const who = caller(ctx);
    if (who.role !== 'ENERGY_COMMUNITY')
      throw new HttpError(403, 'FORBIDDEN', 'only for energy communities');
    return who.community;
  }

  function adminCaller(ctx: Ctx) {
    if (caller(ctx).role !== 'ADMIN')
      throw new HttpError(403, 'FORBIDDEN', 'only for the platform admin');
  }

  function marketRecord(date: string): MarketRecord {
    if (!isValidDate(date))
      throw new HttpError(400, 'INVALID_DELIVERY_DATE', 'deliveryDate must be YYYY-MM-DD');
    const record = state.markets.get(date);
    if (!record) throw new HttpError(404, 'MARKET_NOT_FOUND', `no market for ${date}`);
    // the market closes itself at closesAt
    if (
      record.market.status === 'OPEN' &&
      Temporal.Instant.compare(now(), Temporal.Instant.from(record.market.closesAt)) >= 0
    ) {
      closeAndSettle(record);
    }
    return record;
  }

  function closeAndSettle(record: MarketRecord) {
    const at = now().toString();
    const date = record.market.deliveryDate;
    const open = state.positions.filter((p) => p.deliveryDate === date && p.status === 'OPEN');
    for (const p of open) {
      p.status = 'CLOSED';
      p.updatedAt = at;
    }
    record.market = { ...record.market, status: 'CLOSED', closedAt: at };
    const input: SettlementPosition[] = open.map((p) => ({
      id: p.id,
      energyCommunityId: p.energyCommunityId,
      type: p.type,
      quantityWh: p.quantityWh,
      priceExpectationEurPerKwh: p.priceExpectationEurPerKwh,
      createdAt: p.createdAt,
    }));
    record.settlement = settle({
      deliveryDate: date,
      positions: input,
      prices: options.prices,
      rule: options.rule,
      reserveCapacityWh: state.mode === 'reserve-outage' ? 0 : Number.POSITIVE_INFINITY,
      settledAt: at,
      ruleVersion: `sim-${options.name}-${options.rule}-1`,
    });
    for (const p of open) {
      p.status = 'PROCESSED';
      p.updatedAt = at;
    }
    record.market = { ...record.market, status: 'SETTLED', settledAt: at };
  }

  function ownPosition(ctx: Ctx, community: Community): PositionRecord {
    const position = state.positions.find((p) => p.id === ctx.params.id);
    if (!position) throw new HttpError(404, 'POSITION_NOT_FOUND', 'position not found');
    if (position.energyCommunityId !== community.id)
      throw new HttpError(403, 'FORBIDDEN', 'position of another community');
    return position;
  }

  function assertOpen(record: MarketRecord) {
    if (record.market.status !== 'OPEN')
      throw new HttpError(
        409,
        'MARKET_CLOSED',
        `market ${record.market.deliveryDate} is ${record.market.status}`,
      );
  }

  const publicPosition = ({ quantityWh: _wh, ...position }: PositionRecord): Position => position;

  function addPosition(
    community: Community,
    body: {
      deliveryDate: string;
      type: 'OFFER' | 'DEMAND';
      quantityKwh: number;
      priceExpectationEurPerKwh?: number;
    },
  ): PositionRecord {
    const at = now().toString();
    const position: PositionRecord = {
      id: randomUUID(),
      energyCommunityId: community.id,
      deliveryDate: body.deliveryDate,
      intervalStart: null,
      type: body.type,
      quantityKwh: body.quantityKwh,
      ...(body.priceExpectationEurPerKwh === undefined
        ? {}
        : { priceExpectationEurPerKwh: body.priceExpectationEurPerKwh }),
      status: 'OPEN',
      rejectionReason: null,
      createdAt: at,
      updatedAt: at,
      quantityWh: toWh(body.quantityKwh),
    };
    state.positions.push(position);
    return position;
  }

  function submitPosition(ctx: Ctx): Reply {
    const community = communityCaller(ctx);
    const key = ctx.headers['idempotency-key'];
    if (typeof key !== 'string' || key.length < 8 || key.length > 100) {
      throw new HttpError(400, 'VALIDATION_FAILED', 'Idempotency-Key header is required');
    }
    const fingerprint = JSON.stringify(ctx.body ?? null);
    const known = idempotency.get(`${community.id}|${key}`);
    if (known) {
      if (known.fingerprint !== fingerprint)
        throw new HttpError(
          409,
          'IDEMPOTENCY_KEY_REUSED',
          'Idempotency-Key was used with another request',
        );
      return known.reply;
    }
    const body = (ctx.body ?? {}) as Record<string, unknown>;
    if (!isValidDate(body.deliveryDate))
      throw new HttpError(400, 'INVALID_DELIVERY_DATE', 'deliveryDate must be YYYY-MM-DD');
    if (body.type !== 'OFFER' && body.type !== 'DEMAND')
      throw new HttpError(400, 'INVALID_POSITION_TYPE', 'type must be OFFER or DEMAND');
    if (!validQuantity(body.quantityKwh))
      throw new HttpError(
        400,
        'INVALID_QUANTITY',
        'quantityKwh must be > 0 with at most 3 decimals',
      );
    const price = body.priceExpectationEurPerKwh;
    if (price !== undefined && (typeof price !== 'number' || price < 0 || body.type !== 'OFFER')) {
      throw new HttpError(400, 'INVALID_PRICE', 'priceExpectationEurPerKwh only for offers, >= 0');
    }
    if (body.energyCommunityId !== undefined && body.energyCommunityId !== community.id) {
      throw new HttpError(403, 'FORBIDDEN', 'energyCommunityId of another community');
    }
    if (state.mode === 'reject')
      throw new HttpError(
        403,
        'ENERGY_COMMUNITY_NOT_ACTIVE',
        'energy community is not active on this platform',
      );
    const record = marketRecord(body.deliveryDate);
    assertOpen(record);
    const existing = state.positions.find(
      (p) =>
        p.energyCommunityId === community.id &&
        p.deliveryDate === body.deliveryDate &&
        p.status !== 'CANCELLED',
    );
    if (existing)
      throw new HttpError(
        409,
        'POSITION_ALREADY_EXISTS',
        `position ${existing.id} already exists for ${body.deliveryDate}`,
      );
    const position = addPosition(community, {
      deliveryDate: body.deliveryDate,
      type: body.type,
      quantityKwh: body.quantityKwh,
      ...(typeof price === 'number' ? { priceExpectationEurPerKwh: price } : {}),
    });
    const reply: Reply = {
      status: 201,
      body: publicPosition(position),
      headers: { 'Api-Version': '0.3.1' },
    };
    idempotency.set(`${community.id}|${key}`, { fingerprint, reply });
    return reply;
  }

  function updatePosition(ctx: Ctx): Reply {
    const community = communityCaller(ctx);
    const position = ownPosition(ctx, community);
    const body = (ctx.body ?? {}) as Record<string, unknown>;
    if (!validQuantity(body.quantityKwh))
      throw new HttpError(
        400,
        'INVALID_QUANTITY',
        'quantityKwh must be > 0 with at most 3 decimals',
      );
    assertOpen(marketRecord(position.deliveryDate));
    if (position.status !== 'OPEN')
      throw new HttpError(409, 'POSITION_NOT_MODIFIABLE', `position is ${position.status}`);
    position.quantityKwh = body.quantityKwh;
    position.quantityWh = toWh(body.quantityKwh);
    position.updatedAt = now().toString();
    return { status: 200, body: publicPosition(position) };
  }

  function cancelPosition(ctx: Ctx): Reply {
    const community = communityCaller(ctx);
    const position = ownPosition(ctx, community);
    if (position.status === 'CANCELLED') return { status: 200, body: publicPosition(position) };
    assertOpen(marketRecord(position.deliveryDate));
    if (position.status !== 'OPEN')
      throw new HttpError(409, 'POSITION_NOT_MODIFIABLE', `position is ${position.status}`);
    position.status = 'CANCELLED';
    position.updatedAt = now().toString();
    return { status: 200, body: publicPosition(position) };
  }

  function settledRecord(ctx: Ctx): MarketRecord & { settlement: Settlement } {
    const record = marketRecord(ctx.params.date ?? '');
    if (!record.settlement)
      throw new HttpError(
        409,
        'MARKET_NOT_SETTLED',
        `market ${record.market.deliveryDate} is ${record.market.status}`,
      );
    return record as MarketRecord & { settlement: Settlement };
  }

  function visibleTo(who: Caller) {
    return <T extends { energyCommunityId: string }>(items: T[]) =>
      who.role === 'ADMIN' ? items : items.filter((i) => i.energyCommunityId === who.community.id);
  }

  // simulator only: open a market and add the positions of the simulated communities
  function openMarket(ctx: Ctx): Reply {
    adminCaller(ctx);
    const body = (ctx.body ?? {}) as Record<string, unknown>;
    if (!isValidDate(body.deliveryDate))
      throw new HttpError(400, 'INVALID_DELIVERY_DATE', 'deliveryDate must be YYYY-MM-DD');
    const scenario = (body.scenario ?? 'balanced') as Scenario;
    if (!(scenario in SCENARIOS))
      throw new HttpError(
        400,
        'VALIDATION_FAILED',
        `scenario must be one of ${Object.keys(SCENARIOS).join(', ')}`,
      );
    const closesAt =
      typeof body.closesAt === 'string'
        ? Temporal.Instant.from(body.closesAt)
        : now().add({ minutes: typeof body.minutesOpen === 'number' ? body.minutesOpen : 60 });
    if (state.markets.has(body.deliveryDate))
      throw new HttpError(409, 'VALIDATION_FAILED', `market ${body.deliveryDate} exists`);
    const market: Market = {
      deliveryDate: body.deliveryDate,
      resolution: 'DAY',
      status: 'OPEN',
      prices: {
        deliveryDate: body.deliveryDate,
        buyPriceEurPerKwh: options.prices.buy,
        sellPriceEurPerKwh: options.prices.sell,
        reservePriceEurPerKwh: options.prices.reserve,
      },
      closesAt: closesAt.toString(),
      closedAt: null,
      settledAt: null,
      failureReason: null,
    } as Market;
    state.markets.set(body.deliveryDate, { market, scenario });
    SCENARIOS[scenario].forEach((p, i) => {
      addPosition(communities[i + 1]!, {
        deliveryDate: body.deliveryDate as string,
        type: p.type,
        quantityKwh: p.kwh,
        ...('price' in p ? { priceExpectationEurPerKwh: p.price } : {}),
      });
    });
    return { status: 201, body: { ...market, scenario } };
  }

  /**
   * Mode lost-answer: the handler runs and its change stays, but the first successful answer to
   * each distinct request (method, path, Idempotency-Key, body) is replaced by a 504.
   */
  function mayLoseAnswer(handler: (ctx: Ctx) => Reply) {
    return (ctx: Ctx): Reply => {
      const reply = handler(ctx);
      if (state.mode !== 'lost-answer' || reply.status >= 300) return reply;
      const request = [
        ctx.method,
        ctx.url.pathname,
        String(ctx.headers['idempotency-key'] ?? ''),
        JSON.stringify(ctx.body ?? null),
      ].join(' ');
      if (lostAnswers.has(request)) return reply;
      lostAnswers.add(request);
      return {
        status: 504,
        body: {
          code: 'INTERNAL_ERROR',
          message: 'gateway timeout: the request was carried out, the answer was lost (simulated)',
          requestId: ctx.requestId,
        },
      };
    };
  }

  const routes = [
    route('GET', '/health/live', () => ({ status: 200, body: { status: 'UP' } })),
    route('GET', '/health/ready', () => ({ status: 200, body: { status: 'UP' } })),
    route('GET', '/me', (ctx) => {
      const who = caller(ctx);
      return {
        status: 200,
        body:
          who.role === 'ADMIN'
            ? { role: 'ADMIN' }
            : {
                role: 'ENERGY_COMMUNITY',
                energyCommunity: {
                  id: who.community.id,
                  communityCode: who.community.code,
                  name: who.community.name,
                  status: 'ACTIVE',
                },
              },
      };
    }),
    route('GET', '/markets', (ctx) => {
      caller(ctx);
      const status = ctx.url.searchParams.get('status');
      const markets = [...state.markets.keys()].sort().map((date) => marketRecord(date).market);
      return { status: 200, body: status ? markets.filter((m) => m.status === status) : markets };
    }),
    route('GET', '/markets/:date', (ctx) => {
      caller(ctx);
      return { status: 200, body: marketRecord(ctx.params.date ?? '').market };
    }),
    route('POST', '/markets/:date/close', (ctx) => {
      adminCaller(ctx);
      const record = marketRecord(ctx.params.date ?? '');
      if (record.market.status === 'OPEN') closeAndSettle(record);
      return { status: record.market.status === 'SETTLED' ? 200 : 202, body: record.market };
    }),
    route('GET', '/markets/:date/result', (ctx) => {
      adminCaller(ctx);
      return { status: 200, body: settledRecord(ctx).settlement.result };
    }),
    route('GET', '/markets/:date/allocations', (ctx) => ({
      status: 200,
      body: visibleTo(caller(ctx))(settledRecord(ctx).settlement.allocations),
    })),
    route('GET', '/markets/:date/trades', (ctx) => ({
      status: 200,
      body: visibleTo(caller(ctx))(settledRecord(ctx).settlement.trades),
    })),
    route('POST', '/positions', mayLoseAnswer(submitPosition)),
    route('GET', '/positions', (ctx) => {
      const who = caller(ctx);
      const date = ctx.url.searchParams.get('deliveryDate');
      const list = visibleTo(who)(state.positions).filter((p) => !date || p.deliveryDate === date);
      return { status: 200, body: list.map(publicPosition) };
    }),
    route('GET', '/positions/:id', (ctx) => ({
      status: 200,
      body: publicPosition(ownPosition(ctx, communityCaller(ctx))),
    })),
    route('PUT', '/positions/:id', mayLoseAnswer(updatePosition)),
    route('DELETE', '/positions/:id', cancelPosition),
    route('POST', '/sim/markets', openMarket),
    route('POST', '/sim/mode', (ctx) => {
      adminCaller(ctx);
      const mode = (ctx.body as { mode?: string } | undefined)?.mode;
      if (!FAULT_MODES.includes(mode as FaultMode))
        throw new HttpError(
          400,
          'VALIDATION_FAILED',
          `mode must be one of ${FAULT_MODES.join(', ')}`,
        );
      state.mode = mode as FaultMode;
      return { status: 200, body: { platform: options.name, mode: state.mode } };
    }),
    route('GET', '/sim/state', (ctx) => {
      adminCaller(ctx);
      return {
        status: 200,
        body: {
          platform: options.name,
          rule: options.rule,
          mode: state.mode,
          communities: communities.map(({ apiKey: _k, ...c }) => c),
          markets: [...state.markets.values()].map((m) => ({
            ...m.market,
            scenario: m.scenario,
            result: m.settlement?.result ?? null,
          })),
        },
      };
    }),
  ];

  async function before(ctx: Ctx): Promise<Reply | undefined> {
    if (ctx.url.pathname.startsWith('/sim/')) return undefined;
    if (state.mode === 'down')
      return {
        status: 503,
        body: {
          code: 'INTERNAL_ERROR',
          message: 'platform down (simulated)',
          requestId: ctx.requestId,
        },
      };
    if (state.mode === 'slow') await sleep(15_000);
    if (
      state.mode === 'flaky' &&
      ctx.url.pathname.startsWith('/positions') &&
      ctx.method !== 'GET'
    ) {
      const key = `${ctx.method} ${ctx.url.pathname} ${String(ctx.headers['idempotency-key'] ?? '')}`;
      const n = (attempts.get(key) ?? 0) + 1;
      attempts.set(key, n);
      if (n <= 2)
        return {
          status: 503,
          body: {
            code: 'INTERNAL_ERROR',
            message: `temporarily unavailable (simulated, attempt ${n})`,
            requestId: ctx.requestId,
          },
        };
    }
    return undefined;
  }

  return {
    server: createJsonServer({
      name: `platform ${options.name}`,
      routes,
      before,
      errorBody: errorReply,
    }),
    state,
  };
}

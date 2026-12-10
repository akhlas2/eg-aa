import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import type { Server } from 'node:http';
import type { components } from '@eg-aa/contracts/ait';
import {
  createJsonServer,
  HttpError,
  isValidDate,
  route,
  UUID,
  type Ctx,
  type Reply,
} from './http.ts';

type Schemas = components['schemas'];
type Forecast = Schemas['Forecast'];
type ForecastResult = Schemas['ForecastResult'];

/**
 * Behaviour of the stand-in, switchable at runtime (POST /sim/mode):
 * - ok: forecasts complete after `delayMs`
 * - down: every request answers 503
 * - slow: forecasts stay PENDING for 10 minutes (longer than eg-aa waits)
 * - fail: forecasts end with status FAILED
 * - absurd: the forecast is ten times the plausible value (tests eg-aa's plausibility check)
 */
export const AIT_MODES = ['ok', 'down', 'slow', 'fail', 'absurd'] as const;
export type AitMode = (typeof AIT_MODES)[number];

export interface DayValues {
  consumptionKwh: number;
  productionKwh: number;
}

/**
 * Past daily totals of the community, one line per day: `day,consumptionKwh,productionKwh`
 * (written by `pnpm sim:fixture` from the local database). Without it a seasonal model is used.
 */
export function loadFixture(path: string | undefined): Map<string, DayValues> {
  const days = new Map<string, DayValues>();
  if (!path || !existsSync(path)) return days;
  for (const line of readFileSync(path, 'utf8').split(/\r?\n/)) {
    const [day, consumption, production] = line.split(',');
    if (day && isValidDate(day) && consumption && production) {
      days.set(day, { consumptionKwh: Number(consumption), productionKwh: Number(production) });
    }
  }
  return days;
}

/** Deterministic noise in [-1, 1] per day, so the same request always gets the same forecast. */
function noise(seed: string): number {
  return (createHash('sha1').update(seed).digest().readUInt16BE(0) / 0xffff) * 2 - 1;
}

/**
 * Forecast for a delivery day: the same day one year earlier from the fixture, otherwise a seasonal
 * model of the preset (constant consumption, PV production peaking in June), plus a few percent error.
 */
export function forecastDay(
  day: string,
  fixture: Map<string, DayValues>,
  errorPct: number,
): DayValues {
  const date = Temporal.PlainDate.from(day);
  const lastYear = fixture.get(date.subtract({ years: 1 }).toString());
  const base: DayValues = lastYear ?? {
    consumptionKwh: 1438.4,
    productionKwh: 1220 + 950 * Math.cos((2 * Math.PI * (date.dayOfYear - 172)) / 365),
  };
  const factor = 1 + (errorPct / 100) * noise(day);
  return {
    consumptionKwh: Math.round(base.consumptionKwh * 1000) / 1000,
    productionKwh: Math.round(base.productionKwh * factor * 1000) / 1000,
  };
}

export interface AitOptions {
  /** API key of the community under test and its community ID */
  apiKey: string;
  communityId: string;
  adminToken: string;
  delayMs?: number;
  errorPct?: number;
  mode?: AitMode;
  fixture?: Map<string, DayValues>;
  now?: () => Temporal.Instant;
}

interface Job {
  request: Schemas['ForecastRequest'];
  fingerprint: string;
  receivedAt: Temporal.Instant;
  modeAtRequest: AitMode;
}

const problem = (error: HttpError, ctx: Ctx): Reply => ({
  status: error.status,
  contentType: 'application/problem+json',
  body: {
    type: `about:blank#${error.code}`,
    title: error.message,
    status: error.status,
    instance: ctx.url.pathname,
  },
});

export function createAitStandIn(options: AitOptions): {
  server: Server;
  state: { mode: AitMode };
} {
  const now = options.now ?? (() => Temporal.Now.instant());
  const state = { mode: options.mode ?? ('ok' as AitMode) };
  const jobs = new Map<string, Job>();
  const fixture = options.fixture ?? new Map();

  function authorize(ctx: Ctx) {
    if (ctx.headers.authorization !== `Bearer ${options.apiKey}`) {
      throw new HttpError(401, 'UNAUTHORIZED', 'missing or invalid API key');
    }
  }

  function view(job: Job): Forecast {
    const doneAt = job.receivedAt.add({
      milliseconds: job.modeAtRequest === 'slow' ? 600_000 : (options.delayMs ?? 1500),
    });
    const base = { ...job.request, receivedAt: job.receivedAt.toString() };
    if (Temporal.Instant.compare(now(), doneAt) < 0) {
      return { ...base, status: 'PENDING', completedAt: null, result: null, error: null };
    }
    if (job.modeAtRequest === 'fail') {
      return {
        ...base,
        status: 'FAILED',
        completedAt: doneAt.toString(),
        result: null,
        error: {
          type: 'about:blank#model-failed',
          title: 'Forecast model failed (simulated)',
          status: 500,
        },
      };
    }
    const values = forecastDay(job.request.deliveryDay, fixture, options.errorPct ?? 5);
    const scale = job.modeAtRequest === 'absurd' ? 10 : 1;
    const netKwh = Math.round((values.productionKwh - values.consumptionKwh) * scale * 1000) / 1000;
    const result: ForecastResult = {
      consumptionKwh: values.consumptionKwh * scale,
      productionKwh: values.productionKwh * scale,
      netKwh,
      uncertainty: {
        netKwhLower: Math.round(netKwh - 150),
        netKwhUpper: Math.round(netKwh + 150),
        level: 0.8,
      },
      quality: { backtestMaeNetKwh: 120, backtestDays: 30 },
      modelVersion: fixture.size > 0 ? 'sim-ait-last-year-1' : 'sim-ait-seasonal-1',
      dataUntil: Temporal.PlainDate.from(job.request.deliveryDay).subtract({ days: 2 }).toString(),
      weatherSource: 'simulated',
      weatherFallback: false,
    };
    return { ...base, status: 'DONE', completedAt: doneAt.toString(), result, error: null };
  }

  function create(ctx: Ctx): Reply {
    authorize(ctx);
    const body = (ctx.body ?? {}) as Record<string, unknown>;
    if (typeof body.requestId !== 'string' || !UUID.test(body.requestId))
      throw new HttpError(400, 'validation', 'requestId must be a UUID');
    if (!isValidDate(body.deliveryDay))
      throw new HttpError(400, 'validation', 'deliveryDay must be YYYY-MM-DD');
    if (typeof body.communityId !== 'string')
      throw new HttpError(400, 'validation', 'communityId is required');
    if (body.communityId !== options.communityId)
      throw new HttpError(403, 'forbidden', 'the API key belongs to another community');
    const request = {
      requestId: body.requestId,
      communityId: body.communityId,
      deliveryDay: body.deliveryDay,
    };
    const fingerprint = JSON.stringify(request);
    const known = jobs.get(request.requestId);
    if (known) {
      if (known.fingerprint !== fingerprint)
        throw new HttpError(409, 'conflict', 'requestId was used with another payload');
      return { status: 200, body: view(known) };
    }
    jobs.set(request.requestId, {
      request,
      fingerprint,
      receivedAt: now(),
      modeAtRequest: state.mode,
    });
    const statusUrl = `/v1/forecasts/${request.requestId}`;
    return {
      status: 202,
      body: { requestId: request.requestId, status: 'PENDING', statusUrl },
      headers: { Location: statusUrl },
    };
  }

  const routes = [
    route('GET', '/health', () => ({ status: 200, body: { status: 'UP' } })),
    route('POST', '/v1/forecasts', create),
    route('GET', '/v1/forecasts/:requestId', (ctx) => {
      authorize(ctx);
      const job = jobs.get(ctx.params.requestId ?? '');
      if (!job) throw new HttpError(404, 'not-found', 'unknown requestId');
      return { status: 200, body: view(job) };
    }),
    route('POST', '/sim/mode', (ctx) => {
      if (ctx.headers.authorization !== `Bearer ${options.adminToken}`)
        throw new HttpError(401, 'UNAUTHORIZED', 'admin token required');
      const mode = (ctx.body as { mode?: string } | undefined)?.mode;
      if (!AIT_MODES.includes(mode as AitMode))
        throw new HttpError(400, 'validation', `mode must be one of ${AIT_MODES.join(', ')}`);
      state.mode = mode as AitMode;
      return { status: 200, body: { service: 'ait', mode: state.mode } };
    }),
  ];

  const before = (ctx: Ctx): Reply | undefined =>
    state.mode === 'down' && !ctx.url.pathname.startsWith('/sim/')
      ? {
          status: 503,
          contentType: 'application/problem+json',
          body: {
            type: 'about:blank#unavailable',
            title: 'Service unavailable (simulated)',
            status: 503,
          },
        }
      : undefined;

  return { server: createJsonServer({ name: 'ait', routes, before, errorBody: problem }), state };
}

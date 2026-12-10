import { randomUUID } from 'node:crypto';
import type { Server } from 'node:http';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { createAitStandIn } from './ait.ts';
import { listen } from './http.ts';
import { createPlatform } from './imc.ts';

process.env.SIM_LOG = 'off';

let clock = Temporal.Instant.from('2026-12-10T10:00:00Z');
const now = () => clock;
const servers: Server[] = [];
let platformUrl = '';
let aitUrl = '';

beforeAll(async () => {
  const platform = createPlatform({
    name: 'T',
    rule: 'proportional',
    prices: { buy: 0.08, sell: 0.12, reserve: 0.25 },
    adminToken: 'admin',
    community: { code: 'eg-aa', apiKey: 'key-eg-aa' },
    now,
  });
  const ait = createAitStandIn({
    apiKey: 'ait-key',
    communityId: 'eg-aa',
    adminToken: 'admin',
    delayMs: 1000,
    now,
  });
  servers.push(platform.server, ait.server);
  platformUrl = `http://127.0.0.1:${await listen(platform.server, 0, '127.0.0.1')}`;
  aitUrl = `http://127.0.0.1:${await listen(ait.server, 0, '127.0.0.1')}`;
});
afterAll(() => servers.forEach((s) => s.close()));

async function call(
  base: string,
  method: string,
  path: string,
  headers: Record<string, string>,
  body?: unknown,
) {
  const response = await fetch(base + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  return { status: response.status, body: (text ? JSON.parse(text) : null) as unknown };
}
type Row = Record<string, unknown>;
const obj = (body: unknown) => body as Row;
const list = (body: unknown) => body as Row[];
const admin = { Authorization: 'Bearer admin' };
const eg = { 'X-API-Key': 'key-eg-aa' };

describe('IMC platform', () => {
  const day = '2026-12-11';
  const offer = { deliveryDate: day, type: 'OFFER', quantityKwh: 250.5 };

  it('opens a market with the positions of the simulated communities', async () => {
    const opened = await call(platformUrl, 'POST', '/sim/markets', admin, {
      deliveryDate: day,
      scenario: 'balanced',
    });
    expect(opened.status).toBe(201);
    const markets = await call(platformUrl, 'GET', '/markets?status=OPEN', eg);
    expect(list(markets.body).map((m) => m.deliveryDate)).toEqual([day]);
  });

  it('rejects requests without credentials and positions without Idempotency-Key', async () => {
    expect((await call(platformUrl, 'GET', '/markets', {})).status).toBe(401);
    expect((await call(platformUrl, 'POST', '/positions', eg, offer)).status).toBe(400);
  });

  it('replays a repeated submission instead of creating a second position', async () => {
    const key = { ...eg, 'Idempotency-Key': randomUUID() };
    const first = await call(platformUrl, 'POST', '/positions', key, offer);
    const again = await call(platformUrl, 'POST', '/positions', key, offer);
    expect(first.status).toBe(201);
    expect(again).toEqual(first);
    const reused = await call(platformUrl, 'POST', '/positions', key, { ...offer, quantityKwh: 1 });
    expect(obj(reused.body).code).toBe('IDEMPOTENCY_KEY_REUSED');
    const second = await call(
      platformUrl,
      'POST',
      '/positions',
      { ...eg, 'Idempotency-Key': randomUUID() },
      offer,
    );
    expect(obj(second.body).code).toBe('POSITION_ALREADY_EXISTS');
  });

  it('allows a correction before close, refuses it after close and keeps the trade', async () => {
    const [own] = list((await call(platformUrl, 'GET', `/positions?deliveryDate=${day}`, eg)).body);
    const corrected = await call(platformUrl, 'PUT', `/positions/${own!.id}`, eg, {
      quantityKwh: 300,
    });
    expect(obj(corrected.body).quantityKwh).toBe(300);
    const closed = await call(platformUrl, 'POST', `/markets/${day}/close`, admin);
    expect(obj(closed.body).status).toBe('SETTLED');
    const late = await call(platformUrl, 'PUT', `/positions/${own!.id}`, eg, { quantityKwh: 10 });
    expect(obj(late.body).code).toBe('MARKET_CLOSED');
    const trades = await call(platformUrl, 'GET', `/markets/${day}/trades`, eg);
    // scenario "balanced" balances the simulated communities; with eg-aa's 300 kWh the market has
    // an oversupply (900 kWh offered, 600 kWh demanded), so every offer gets two thirds
    expect(trades.body).toHaveLength(1);
    expect(list(trades.body)[0]).toMatchObject({ direction: 'PLATFORM_BUYS', quantityKwh: 200 });
  });

  it('shows a community only its own allocations; the result only to the admin', async () => {
    const own = await call(platformUrl, 'GET', `/markets/${day}/allocations`, eg);
    expect(own.body).toHaveLength(1);
    expect((await call(platformUrl, 'GET', `/markets/${day}/result`, eg)).status).toBe(403);
    expect(
      obj((await call(platformUrl, 'GET', `/markets/${day}/result`, admin)).body).totalDemandKwh,
    ).toBe(600);
  });
});

describe('IMC platform, mode lost-answer', () => {
  const day = '2026-12-12';
  const demand = { deliveryDate: day, type: 'DEMAND', quantityKwh: 634.569 };
  let url = '';

  beforeAll(async () => {
    const platform = createPlatform({
      name: 'L',
      rule: 'proportional',
      prices: { buy: 0.09, sell: 0.12, reserve: 0.28 },
      mode: 'lost-answer',
      adminToken: 'admin',
      community: { code: 'eg-aa', apiKey: 'key-eg-aa' },
      now,
    });
    servers.push(platform.server);
    url = `http://127.0.0.1:${await listen(platform.server, 0, '127.0.0.1')}`;
    await call(url, 'POST', '/sim/markets', admin, { deliveryDate: day, scenario: 'undersupply' });
  });

  // a community sees only its own positions, so the list below holds eg-aa's alone
  it('stores the position although the first answer is lost; the retry gets the same one', async () => {
    const key = { ...eg, 'Idempotency-Key': randomUUID() };
    const lost = await call(url, 'POST', '/positions', key, demand);
    expect(lost.status).toBe(504);
    const stored = await call(url, 'GET', `/positions?deliveryDate=${day}`, eg);
    expect(stored.body).toHaveLength(1);
    const retry = await call(url, 'POST', '/positions', key, demand);
    expect(retry.status).toBe(201);
    expect(obj(retry.body).id).toBe(list(stored.body)[0]!.id);
    expect((await call(url, 'GET', `/positions?deliveryDate=${day}`, eg)).body).toHaveLength(1);
  });

  it('applies a correction whose answer is lost; repeating it changes nothing more', async () => {
    const [own] = list((await call(url, 'GET', `/positions?deliveryDate=${day}`, eg)).body);
    const lost = await call(url, 'PUT', `/positions/${own!.id}`, eg, { quantityKwh: 648.639 });
    expect(lost.status).toBe(504);
    const after = await call(url, 'GET', `/positions/${own!.id}`, eg);
    expect(obj(after.body).quantityKwh).toBe(648.639);
    const retry = await call(url, 'PUT', `/positions/${own!.id}`, eg, { quantityKwh: 648.639 });
    expect(retry.status).toBe(200);
    expect((await call(url, 'GET', `/positions?deliveryDate=${day}`, eg)).body).toHaveLength(1);
  });
});

describe('AIT stand-in', () => {
  const auth = { Authorization: 'Bearer ait-key' };
  const request = { requestId: randomUUID(), communityId: 'eg-aa', deliveryDay: '2026-12-11' };

  it('accepts a forecast request asynchronously and is idempotent', async () => {
    const first = await call(aitUrl, 'POST', '/v1/forecasts', auth, request);
    expect(first.status).toBe(202);
    const again = await call(aitUrl, 'POST', '/v1/forecasts', auth, request);
    expect(again.status).toBe(200);
    const conflict = await call(aitUrl, 'POST', '/v1/forecasts', auth, {
      ...request,
      deliveryDay: '2026-12-12',
    });
    expect(conflict.status).toBe(409);
  });

  it('answers PENDING first and DONE after the delay', async () => {
    const pending = await call(aitUrl, 'GET', `/v1/forecasts/${request.requestId}`, auth);
    expect(obj(pending.body).status).toBe('PENDING');
    clock = clock.add({ seconds: 2 });
    const done = await call(aitUrl, 'GET', `/v1/forecasts/${request.requestId}`, auth);
    expect(obj(done.body).status).toBe('DONE');
    expect(obj(obj(done.body).result).dataUntil).toBe('2026-12-09');
  });

  it('refuses a request for another community', async () => {
    const foreign = await call(aitUrl, 'POST', '/v1/forecasts', auth, {
      ...request,
      requestId: randomUUID(),
      communityId: 'eg-xyz',
    });
    expect(foreign.status).toBe(403);
  });
});

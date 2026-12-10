import { spawn, type ChildProcess } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import type { ConfigService } from '@nestjs/config';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { PartnerError } from '../common/partner-http.js';
import type { Env } from '../config/env.js';
import { ImcClient, type Position } from './imc.client.js';

// Our IMC client against the real partner simulator, platform C in mode "lost-answer": the
// platform carries out a request, but the first answer is lost (504, as from a gateway that gave
// up waiting). A retry must not create a second position (threat P4).

const simMain = fileURLToPath(new URL('../../../partner-sim/src/main.ts', import.meta.url));
// local test values for this test's own simulator process, not credentials
const imcKey = 'test-imc-key';
const adminToken = 'test-admin-token';
const day = '2026-12-12';

let sim: ChildProcess | undefined;
let baseUrl = '';

function startSimulator(): Promise<string> {
  const child = spawn(process.execPath, [simMain], {
    env: {
      ...process.env,
      SIM_ROLES: 'C',
      SIM_C_MODE: 'lost-answer',
      SIM_C_PORT: '0',
      SIM_HOST: '127.0.0.1',
      SIM_IMC_KEY: imcKey,
      SIM_ADMIN_TOKEN: adminToken,
      SIM_LOG: 'off',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  sim = child;
  return new Promise((resolve, reject) => {
    let output = '';
    const onData = (chunk: Buffer) => {
      output += chunk.toString();
      const match = /Platform C\s+(http:\/\/[\d.]+:\d+)/.exec(output);
      if (match?.[1]) resolve(match[1]);
    };
    child.stdout.on('data', onData);
    child.stderr.on('data', onData);
    child.once('exit', (code) =>
      reject(new Error(`simulator exited with ${code}: ${output.slice(0, 500)}`)),
    );
  });
}

async function simCall(
  method: string,
  path: string,
  headers: Record<string, string>,
  body?: unknown,
) {
  const response = await fetch(baseUrl + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: response.status, body: (await response.json()) as unknown };
}

/** eg-aa's positions for the day, as the platform stores them (a community sees only its own). */
async function storedPositions(): Promise<Position[]> {
  return (await simCall('GET', `/positions?deliveryDate=${day}`, { 'X-API-Key': imcKey }))
    .body as Position[];
}

const settings: Partial<Record<keyof Env, unknown>> = {
  IMC_PLATFORM: 'C',
  IMC_API_KEY: imcKey,
  IMC_TIMEOUT_MS: 5_000,
  IMC_RETRIES: 3,
  IMC_RETRY_DELAY_MS: 10,
};
const config = {
  get: (key: keyof Env) => (key === 'IMC_BASE_URL' ? baseUrl : settings[key]),
} as unknown as ConfigService<Env, true>;

beforeAll(async () => {
  baseUrl = await startSimulator();
  const opened = await simCall(
    'POST',
    '/sim/markets',
    { Authorization: `Bearer ${adminToken}` },
    { deliveryDate: day, scenario: 'undersupply' },
  );
  expect(opened.status).toBe(201);
}, 20_000);

afterAll(() => {
  sim?.kill();
});

describe('ImcClient against the simulator when an answer is lost', () => {
  const client = new ImcClient(config);
  let submitted: Position;

  it('submits the position once although the first answer is lost', async () => {
    submitted = await client.submitPosition(
      { deliveryDate: day, type: 'DEMAND', quantityKwh: 634.569 },
      randomUUID(),
    );
    expect(submitted).toMatchObject({ type: 'DEMAND', quantityKwh: 634.569, status: 'OPEN' });
    const stored = await storedPositions();
    expect(stored).toHaveLength(1);
    expect(stored[0]?.id).toBe(submitted.id);
  });

  it('applies a correction once although its first answer is lost', async () => {
    const corrected = await client.updatePosition(submitted.id, 648.639);
    expect(corrected.quantityKwh).toBe(648.639);
    const stored = await storedPositions();
    expect(stored).toHaveLength(1);
    expect(stored[0]?.quantityKwh).toBe(648.639);
  });

  it('refuses a second submission with a new key; the stored position can be looked up', async () => {
    const second = client.submitPosition(
      { deliveryDate: day, type: 'DEMAND', quantityKwh: 648.639 },
      randomUUID(),
    );
    await expect(second).rejects.toMatchObject({
      constructor: PartnerError,
      status: 409,
      code: 'POSITION_ALREADY_EXISTS',
    });
    expect((await client.findPosition(day))?.id).toBe(submitted.id);
    expect(await storedPositions()).toHaveLength(1);
  });
});

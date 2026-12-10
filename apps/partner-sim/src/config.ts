import { fileURLToPath } from 'node:url';
import type { Rule } from './settlement.ts';

// Local test values only: the simulator listens on 127.0.0.1 and holds no real data.
// eg-aa's local .env uses the same keys (apps/api/.env.example).
const env = process.env;

export const host = env.SIM_HOST ?? '127.0.0.1';
export const adminToken = env.SIM_ADMIN_TOKEN ?? 'sim-admin-token';
export const community = env.SIM_COMMUNITY ?? 'eg-aa';
export const aitKey = env.SIM_AIT_KEY ?? 'sim-eg-aa-ait-key';
export const imcKey = env.SIM_IMC_KEY ?? 'sim-eg-aa-imc-key';
export const aitPort = Number(env.SIM_AIT_PORT ?? 4010);
export const fixturePath =
  env.SIM_AIT_FIXTURE ?? fileURLToPath(new URL('../data/daily-totals.csv', import.meta.url));

export interface PlatformConfig {
  name: 'A' | 'B' | 'C';
  rule: Rule;
  prices: { buy: number; sell: number; reserve: number };
  port: number;
}

/** Three platforms with one contract and different rules (course page 10). */
export const platforms: PlatformConfig[] = [
  {
    name: 'A',
    rule: 'proportional',
    prices: { buy: 0.08, sell: 0.12, reserve: 0.25 },
    port: Number(env.SIM_A_PORT ?? 4011),
  },
  {
    name: 'B',
    rule: 'price-rank',
    prices: { buy: 0.07, sell: 0.13, reserve: 0.3 },
    port: Number(env.SIM_B_PORT ?? 4012),
  },
  {
    name: 'C',
    rule: 'proportional',
    prices: { buy: 0.09, sell: 0.12, reserve: 0.28 },
    port: Number(env.SIM_C_PORT ?? 4013),
  },
];

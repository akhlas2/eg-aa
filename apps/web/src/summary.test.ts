import type { DailyBalanceDto } from '@eg-aa/contracts';
import { describe, expect, it } from 'vitest';
import { presetRange } from './analytics';
import { summarize } from './summary';

const day = (overrides: Partial<DailyBalanceDto>): DailyBalanceDto => ({
  day: '2026-06-21',
  distributed: true,
  consumptionKwh: 1000,
  productionKwh: 2000,
  coveredKwh: 800,
  fedInKwh: 2000,
  surplusKwh: 400,
  shortfallKwh: 200,
  netKwh: 200,
  position: 'OFFER',
  coveragePct: 80,
  surplusRatioPct: 20,
  completenessPct: 100,
  ...overrides,
});

describe('summarize', () => {
  it('sums the days and computes D and U from the sums', () => {
    const s = summarize([
      day({}),
      day({
        day: '2026-01-15',
        coveredKwh: 400,
        surplusKwh: 0,
        fedInKwh: 500,
        shortfallKwh: 600,
        netKwh: -600,
        position: 'DEMAND',
      }),
    ]);
    expect(s).toMatchObject({
      days: 2,
      distributedDays: 2,
      offerDays: 1,
      demandDays: 1,
      netKwh: -400,
    });
    expect(s.coveragePct).toBe(60);
    expect(s.surplusRatioPct).toBe(16);
  });

  it('leaves undistributed days out of covered, net, D and U', () => {
    const s = summarize([
      day({}),
      day({
        day: '2026-06-22',
        distributed: false,
        coveredKwh: null,
        fedInKwh: null,
        surplusKwh: null,
        shortfallKwh: null,
        netKwh: null,
        position: 'NONE',
        completenessPct: 44.4,
      }),
    ]);
    expect(s).toMatchObject({
      days: 2,
      distributedDays: 1,
      completeDays: 1,
      consumptionKwh: 2000,
      netKwh: 200,
    });
    expect(s.coveragePct).toBe(80);
  });

  it('has no key figures for an empty range', () => {
    expect(summarize([]).coveragePct).toBeNull();
  });
});

describe('presetRange', () => {
  const data = { from: '2024-11-10', to: '2026-11-25' };

  it('counts back from the last day with data', () => {
    expect(presetRange('30d', data)).toEqual({ from: '2026-10-27', to: '2026-11-25' });
  });

  it('never starts before the first day with data', () => {
    expect(presetRange('all', data)).toEqual({ from: '2024-11-10', to: '2026-11-25' });
  });

  it('is empty without data', () => {
    expect(presetRange('1y', { from: null, to: null })).toBeNull();
  });
});

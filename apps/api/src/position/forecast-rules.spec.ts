import type { DailyBalanceDto } from '@eg-aa/contracts';
import { describe, expect, it } from 'vitest';
import { buildReference, fallbackNet, isPlausible } from './forecast-rules.js';

const balance = (day: string, netKwh: number | null, distributed = true): DailyBalanceDto => ({
  day,
  distributed,
  consumptionKwh: 1438.4,
  productionKwh: 0,
  coveredKwh: null,
  fedInKwh: null,
  surplusKwh: null,
  shortfallKwh: null,
  netKwh,
  position: 'NONE',
  coveragePct: null,
  surplusRatioPct: null,
  completenessPct: 100,
});

const day = Temporal.PlainDate.from('2026-12-11');

describe('buildReference', () => {
  it('takes the same day of the previous year and the mean of the last distributed days up to D-2', () => {
    const reference = buildReference(day, [
      balance('2025-12-11', -1100),
      balance('2026-12-07', -900),
      balance('2026-12-08', -1000),
      balance('2026-12-09', -1100),
      balance('2026-12-10', -5000, false), // D-1: not final yet, and not distributed
    ]);
    expect(reference).toEqual({ sameDayLastYear: -1100, recentMean: -1000 });
    expect(fallbackNet(reference)).toBe(-1100);
  });

  it('ignores undistributed days and falls back to the recent mean', () => {
    const reference = buildReference(day, [
      balance('2025-12-11', null, false),
      balance('2026-12-09', -800),
    ]);
    expect(reference).toEqual({ sameDayLastYear: null, recentMean: -800 });
    expect(fallbackNet(reference)).toBe(-800);
  });

  it('has no fallback without any data', () => {
    expect(fallbackNet(buildReference(day, []))).toBeNull();
  });
});

describe('isPlausible', () => {
  const reference = { sameDayLastYear: -1100, recentMean: null };

  it('accepts a forecast close to the reference', () => {
    expect(isPlausible(-1250, reference)).toBe(true);
    expect(isPlausible(500, reference)).toBe(true); // within 2 x 1,100 kWh
  });

  it('rejects ten times the usual value (threat P11)', () => {
    expect(isPlausible(-11000, reference)).toBe(false);
  });

  it('uses at least 1,000 kWh tolerance around a small reference', () => {
    expect(isPlausible(900, { sameDayLastYear: 50, recentMean: null })).toBe(true);
    expect(isPlausible(1200, { sameDayLastYear: 50, recentMean: null })).toBe(false);
  });
});

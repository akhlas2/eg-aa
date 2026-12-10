import type { DailyBalanceDto } from '@eg-aa/contracts';

/** Net values eg-aa already knows, used as fallback and for the plausibility check (D16). */
export interface ForecastReference {
  /** net of the same Vienna day one year earlier, if that day is distributed */
  sameDayLastYear: number | null;
  /** mean net of the last (up to) 7 distributed days available at forecast time */
  recentMean: number | null;
}

/** Only data up to D-2 is final when the position for D is decided (course timing). */
export function referenceWindow(day: Temporal.PlainDate) {
  return {
    lastYear: day.subtract({ years: 1 }),
    recentFrom: day.subtract({ days: 15 }),
    recentTo: day.subtract({ days: 2 }),
  };
}

export function buildReference(
  day: Temporal.PlainDate,
  balances: readonly DailyBalanceDto[],
): ForecastReference {
  const window = referenceWindow(day);
  const distributed = balances.filter((b) => b.distributed && b.netKwh !== null);
  const lastYear = distributed.find((b) => b.day === window.lastYear.toString());
  const recent = distributed
    .filter((b) => b.day >= window.recentFrom.toString() && b.day <= window.recentTo.toString())
    .slice(-7);
  const mean = recent.length
    ? recent.reduce((sum, b) => sum + (b.netKwh ?? 0), 0) / recent.length
    : null;
  return {
    sameDayLastYear: lastYear?.netKwh ?? null,
    recentMean: mean === null ? null : Math.round(mean * 1000) / 1000,
  };
}

/** The value the fallback uses: same day last year (the simulation repeats yearly), else the recent mean. */
export function fallbackNet(reference: ForecastReference): number | null {
  return reference.sameDayLastYear ?? reference.recentMean;
}

/** A forecast may differ from the reference by 1,000 kWh or twice the reference, whichever is larger. */
export const PLAUSIBILITY_MIN_KWH = 1000;

/**
 * Plausibility check of an AIT forecast (threat P11): a forecast far off the reference would
 * multiply the market exposure, so the fallback is used instead. Without reference everything passes.
 */
export function isPlausible(forecastNet: number, reference: ForecastReference): boolean {
  const ref = fallbackNet(reference);
  if (ref === null) return Number.isFinite(forecastNet);
  return Math.abs(forecastNet - ref) <= Math.max(PLAUSIBILITY_MIN_KWH, 2 * Math.abs(ref));
}

import type { DailyBalanceDto, MonthlyFiguresDto } from '@eg-aa/contracts';
import { decidePosition } from '../position/position-rules.js';

/**
 * Community totals of one day in kWh, per register type. The distribution registers are null
 * until OctoMesh has distributed the day (D+1, 20:00 UTC).
 */
export interface RegisterTotals {
  consumption: number; // 1-1:1.9.0 G.01
  production: number; // 1-1:2.9.0 G.01
  covered: number | null; // 1-1:2.9.0 G.03
  fedIn: number | null; // 1-1:2.9.0 G.01T
  surplus: number | null; // 1-1:2.9.0 P.01T
}

export const OBIS = {
  consumption: '1-1:1.9.0 G.01',
  production: '1-1:2.9.0 G.01',
  covered: '1-1:2.9.0 G.03',
  fedIn: '1-1:2.9.0 G.01T',
  surplus: '1-1:2.9.0 P.01T',
} as const;

const kwh = (value: number) => Math.round(value * 1000) / 1000;
const pct = (part: number, whole: number) =>
  whole > 0 ? Math.round((part / whole) * 1000) / 10 : null;

/**
 * Daily balance as defined by the course (course repository, page 1):
 * surplus = Σ P.01T, shortfall = Σ (consumption − G.03), net = surplus − shortfall.
 * Net > 0 would be an offer, net < 0 a demand. Since G.03 = G.01T − P.01T, net equals fed-in
 * (G.01T) minus consumption: production minus consumption only while every producer takes part
 * with 100 %, otherwise less.
 * A day without distribution values has no balance: it would otherwise look like a demand of
 * its whole consumption.
 */
export function dailyBalance(
  day: string,
  totals: RegisterTotals,
  valueCount: number,
  expectedValues: number,
): DailyBalanceDto {
  const { covered, fedIn, surplus } = totals;
  const base = {
    day,
    consumptionKwh: kwh(totals.consumption),
    productionKwh: kwh(totals.production),
    completenessPct: pct(valueCount, expectedValues) ?? 0,
  };
  if (covered === null || fedIn === null || surplus === null) {
    return {
      ...base,
      distributed: false,
      coveredKwh: null,
      fedInKwh: null,
      surplusKwh: null,
      shortfallKwh: null,
      netKwh: null,
      position: 'NONE',
      coveragePct: null,
      surplusRatioPct: null,
    };
  }
  const shortfall = totals.consumption - covered;
  const net = surplus - shortfall;
  return {
    ...base,
    distributed: true,
    coveredKwh: kwh(covered),
    fedInKwh: kwh(fedIn),
    surplusKwh: kwh(surplus),
    shortfallKwh: kwh(shortfall),
    netKwh: kwh(net),
    position: decidePosition(net).kind,
    coveragePct: pct(covered, totals.consumption),
    surplusRatioPct: pct(surplus, fedIn),
  };
}

/**
 * Sums daily balances per calendar month (YYYY-MM). Input must be sorted by day.
 * Covered, surplus, net and the key figures only count distributed days.
 */
export function monthlyFigures(days: readonly DailyBalanceDto[]): MonthlyFiguresDto[] {
  const months = new Map<string, DailyBalanceDto[]>();
  for (const d of days) {
    const month = d.day.slice(0, 7);
    months.set(month, [...(months.get(month) ?? []), d]);
  }
  return [...months.entries()].map(([month, list]) => {
    const sum = (items: readonly DailyBalanceDto[], pick: (d: DailyBalanceDto) => number | null) =>
      items.reduce((s, d) => s + (pick(d) ?? 0), 0);
    const distributed = list.filter((d) => d.distributed);
    const consumption = sum(list, (d) => d.consumptionKwh);
    const distributedConsumption = sum(distributed, (d) => d.consumptionKwh);
    const covered = sum(distributed, (d) => d.coveredKwh);
    const fedIn = sum(distributed, (d) => d.fedInKwh);
    const surplus = sum(distributed, (d) => d.surplusKwh);
    return {
      month,
      days: list.length,
      distributedDays: distributed.length,
      consumptionKwh: kwh(consumption),
      productionKwh: kwh(sum(list, (d) => d.productionKwh)),
      coveredKwh: kwh(covered),
      fedInKwh: kwh(fedIn),
      surplusKwh: kwh(surplus),
      netKwh: kwh(sum(distributed, (d) => d.netKwh)),
      coveragePct: pct(covered, distributedConsumption),
      surplusRatioPct: pct(surplus, fedIn),
      offerDays: list.filter((d) => d.position === 'OFFER').length,
      demandDays: list.filter((d) => d.position === 'DEMAND').length,
      completenessPct: Math.round((sum(list, (d) => d.completenessPct) / list.length) * 10) / 10,
    };
  });
}

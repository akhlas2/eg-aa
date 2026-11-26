import type { DailyBalanceDto } from '@eg-aa/contracts';

/** Totals and key figures over a range of days, as shown in the stat tiles. */
export interface RangeSummary {
  days: number;
  /** days OctoMesh has distributed; only these count for covered, surplus, net, D and U */
  distributedDays: number;
  completeDays: number;
  consumptionKwh: number;
  productionKwh: number;
  coveredKwh: number;
  surplusKwh: number;
  shortfallKwh: number;
  netKwh: number;
  /** D = Σ covered / Σ consumption */
  coveragePct: number | null;
  /** U = Σ surplus / Σ fed in */
  surplusRatioPct: number | null;
  offerDays: number;
  demandDays: number;
}

const pct = (part: number, whole: number) =>
  whole > 0 ? Math.round((part / whole) * 1000) / 10 : null;

export function summarize(days: readonly DailyBalanceDto[]): RangeSummary {
  const distributed = days.filter((d) => d.distributed);
  const sum = (items: readonly DailyBalanceDto[], pick: (d: DailyBalanceDto) => number | null) =>
    items.reduce((s, d) => s + (pick(d) ?? 0), 0);
  const covered = sum(distributed, (d) => d.coveredKwh);
  const surplus = sum(distributed, (d) => d.surplusKwh);
  return {
    days: days.length,
    distributedDays: distributed.length,
    completeDays: days.filter((d) => d.completenessPct >= 100).length,
    consumptionKwh: sum(days, (d) => d.consumptionKwh),
    productionKwh: sum(days, (d) => d.productionKwh),
    coveredKwh: covered,
    surplusKwh: surplus,
    shortfallKwh: sum(distributed, (d) => d.shortfallKwh),
    netKwh: sum(distributed, (d) => d.netKwh),
    coveragePct: pct(
      covered,
      sum(distributed, (d) => d.consumptionKwh),
    ),
    surplusRatioPct: pct(
      surplus,
      sum(distributed, (d) => d.fedInKwh),
    ),
    offerDays: days.filter((d) => d.position === 'OFFER').length,
    demandDays: days.filter((d) => d.position === 'DEMAND').length,
  };
}

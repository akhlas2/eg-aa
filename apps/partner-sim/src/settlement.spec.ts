import { describe, expect, it } from 'vitest';
import {
  distribute,
  settle,
  type Rule,
  type SettlementInput,
  type SettlementPosition,
} from './settlement.ts';

const prices = { buy: 0.08, sell: 0.12, reserve: 0.25 };
let seq = 0;
const pos = (type: 'OFFER' | 'DEMAND', kwh: number, price?: number): SettlementPosition => {
  seq += 1;
  return {
    id: `p${seq}`,
    energyCommunityId: `ec${seq}`,
    type,
    quantityWh: Math.round(kwh * 1000),
    ...(price === undefined ? {} : { priceExpectationEurPerKwh: price }),
    createdAt: `2026-12-10T10:00:${String(seq).padStart(2, '0')}Z`,
  };
};

const run = (positions: SettlementPosition[], extra: Partial<SettlementInput> = {}) =>
  settle({
    deliveryDate: '2026-12-11',
    positions,
    prices,
    rule: 'proportional' as Rule,
    reserveCapacityWh: Number.POSITIVE_INFINITY,
    settledAt: '2026-12-10T12:00:00Z',
    ruleVersion: 'test',
    ...extra,
  });

/** invariants of contract v0.3.1 that every market result must keep */
function checkInvariants(s: ReturnType<typeof settle>) {
  const sum = (dir: 'PLATFORM_BUYS' | 'PLATFORM_SELLS') =>
    Math.round(
      s.trades.filter((t) => t.direction === dir).reduce((n, t) => n + t.quantityKwh * 1000, 0),
    );
  for (const a of s.allocations) expect(a.allocatedKwh).toBeLessThanOrEqual(a.requestedKwh); // 2
  expect(s.result.totalPurchasedKwh).toBe(
    Math.min(s.result.totalOfferedKwh, s.result.totalDemandKwh),
  ); // 3
  expect(sum('PLATFORM_BUYS')).toBe(Math.round(s.result.totalPurchasedKwh * 1000)); // 6
  expect(sum('PLATFORM_SELLS')).toBe(Math.round(s.result.totalSoldKwh * 1000)); // 6
  for (const t of s.trades) {
    expect(t.quantityKwh).toBeGreaterThan(0);
    expect(t.amountEur).toBe(Math.round(t.quantityKwh * t.priceEurPerKwh * 100) / 100); // 7
  }
  const margin = s.result.salesRevenueEur - s.result.purchaseCostEur - s.result.reserve.costEur;
  expect(s.result.marginEur).toBeCloseTo(margin, 2); // 8
}

describe('settle', () => {
  it('matches the reference example of the contract (oversupply, pro rata)', () => {
    const s = run([pos('OFFER', 100), pos('OFFER', 60), pos('DEMAND', 120)]);
    expect(s.allocations.filter((a) => a.type === 'OFFER').map((a) => a.allocatedKwh)).toEqual([
      75, 45,
    ]);
    expect(s.result.reserve.status).toBe('NOT_NEEDED');
    checkInvariants(s);
  });

  it('balanced market: everything traded, no reserve', () => {
    const s = run([pos('OFFER', 500), pos('DEMAND', 300), pos('DEMAND', 200)]);
    expect(s.allocations.every((a) => a.reason === 'FULLY_ALLOCATED')).toBe(true);
    expect(s.result.reserve.dispatchedKwh).toBe(0);
    checkInvariants(s);
  });

  it('undersupply: all offers used, the reserve covers the rest at the sell price', () => {
    const s = run([pos('OFFER', 200), pos('DEMAND', 900), pos('DEMAND', 700)]);
    expect(s.result.reserve).toMatchObject({
      status: 'COVERED',
      requiredKwh: 1400,
      dispatchedKwh: 1400,
      costEur: 350,
    });
    expect(
      s.trades.filter((t) => t.fromReserve).reduce((n, t) => n + t.quantityKwh, 0),
    ).toBeCloseTo(1400, 3);
    checkInvariants(s);
  });

  it('reserve outage: demands are cut pro rata with reason RESERVE_SHORTAGE', () => {
    const s = run([pos('OFFER', 200), pos('DEMAND', 300), pos('DEMAND', 100)], {
      reserveCapacityWh: 0,
    });
    const demands = s.allocations.filter((a) => a.type === 'DEMAND');
    expect(demands.map((a) => a.allocatedKwh)).toEqual([150, 50]);
    expect(demands.every((a) => a.reason === 'RESERVE_SHORTAGE')).toBe(true);
    expect(s.result.reserve.status).toBe('UNAVAILABLE');
    checkInvariants(s);
  });

  it('no demand: no purchase, no reserve, no sell price', () => {
    const s = run([pos('OFFER', 500), pos('OFFER', 300)]);
    expect(s.trades).toHaveLength(0);
    expect(s.allocations.every((a) => a.reason === 'NOT_NEEDED')).toBe(true);
    expect(s.result.prices.sellPriceEurPerKwh).toBeNull();
    checkInvariants(s);
  });

  it('no offers: the reserve covers the whole demand', () => {
    const s = run([pos('DEMAND', 500), pos('DEMAND', 300)]);
    expect(s.result.reserve).toMatchObject({ requiredKwh: 800, dispatchedKwh: 800 });
    expect(s.trades.every((t) => t.fromReserve)).toBe(true);
    checkInvariants(s);
  });

  it('price-rank serves the cheapest offers first', () => {
    const s = run([pos('OFFER', 1500, 0.09), pos('OFFER', 900, 0.05), pos('DEMAND', 1000)], {
      rule: 'price-rank',
    });
    expect(s.allocations.filter((a) => a.type === 'OFFER').map((a) => a.allocatedKwh)).toEqual([
      100, 900,
    ]);
    checkInvariants(s);
  });

  it('is deterministic: same input, same result (invariant 9)', () => {
    const positions = [pos('OFFER', 333.333), pos('OFFER', 111.111), pos('DEMAND', 200.001)];
    expect(run(positions)).toEqual(run(positions));
    checkInvariants(run(positions));
  });
});

describe('distribute', () => {
  it('hands out the rounding remainder in steps of 1 Wh, earliest first', () => {
    const items = [pos('OFFER', 0.001), pos('OFFER', 0.001), pos('OFFER', 0.001)].map((p) => ({
      pos: p,
      weight: p.quantityWh,
    }));
    const shares = distribute(2, items);
    expect([...shares.values()]).toEqual([1, 1, 0]);
  });
});

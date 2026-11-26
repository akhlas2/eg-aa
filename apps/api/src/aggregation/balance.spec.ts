import { describe, expect, it } from 'vitest';
import { dailyBalance, monthlyFigures } from './balance.js';

// Real values of eg-aa on 21.06.2026 and 15.01.2026 (rounded to 0.1 kWh, checked against the
// imported readings on 26.11.2026). Both satisfy the distribution rule G.03 = G.01T - P.01T.
const summer = {
  consumption: 1438.4,
  production: 1569.2,
  covered: 1149.5,
  fedIn: 1569.0,
  surplus: 419.5,
};
const winter = {
  consumption: 1438.4,
  production: 822.1,
  covered: 721.9,
  fedIn: 822.0,
  surplus: 100.1,
};

describe('dailyBalance', () => {
  it('follows the course definition: net = surplus - (consumption - covered)', () => {
    const b = dailyBalance('2026-06-21', summer, 3456, 3456);
    expect(b.shortfallKwh).toBeCloseTo(288.9, 3);
    expect(b.netKwh).toBeCloseTo(130.6, 3);
    expect(b.position).toBe('OFFER');
  });

  it('equals fed-in minus consumption, not production minus consumption', () => {
    // Because G.03 = G.01T - P.01T, net = G.01T - consumption. With every producer at 100 %
    // participation that is production - consumption up to rounding; with a producer at
    // 50 % (G.01T = half the production) it is not.
    const half = { ...summer, fedIn: 784.6, covered: 700.0, surplus: 84.6 };
    const b = dailyBalance('2026-06-21', half, 3456, 3456);
    expect(b.netKwh).toBeCloseTo(half.fedIn - half.consumption, 3);
    expect(b.netKwh).not.toBeCloseTo(half.production - half.consumption, 0);
    expect(b.position).toBe('DEMAND');
  });

  it('makes a winter day a demand', () => {
    const b = dailyBalance('2026-01-15', winter, 3456, 3456);
    expect(b.position).toBe('DEMAND');
    expect(b.netKwh).toBeCloseTo(-616.4, 3);
  });

  it('computes the key figures D and U', () => {
    const b = dailyBalance('2026-06-21', summer, 3456, 3456);
    expect(b.coveragePct).toBe(79.9);
    expect(b.surplusRatioPct).toBe(26.7);
  });

  it('reports completeness and has no key figures without data', () => {
    const empty = { consumption: 0, production: 0, covered: 0, fedIn: 0, surplus: 0 };
    const b = dailyBalance('2026-06-21', empty, 1728, 3456);
    expect(b.completenessPct).toBe(50);
    expect(b.coveragePct).toBeNull();
    expect(b.surplusRatioPct).toBeNull();
    expect(b.position).toBe('NONE');
  });

  it('has no balance before the day is distributed, instead of a false demand', () => {
    const undistributed = { ...winter, covered: null, fedIn: null, surplus: null };
    const b = dailyBalance('2026-01-15', undistributed, 1536, 3456);
    expect(b).toMatchObject({
      distributed: false,
      consumptionKwh: 1438.4,
      netKwh: null,
      shortfallKwh: null,
      position: 'NONE',
      coveragePct: null,
    });
  });
});

describe('monthlyFigures', () => {
  it('sums days per month and counts offer and demand days', () => {
    const months = monthlyFigures([
      dailyBalance('2026-01-15', winter, 3456, 3456),
      dailyBalance('2026-01-16', winter, 3456, 3456),
      dailyBalance('2026-06-21', summer, 3456, 3456),
    ]);
    expect(months.map((m) => m.month)).toEqual(['2026-01', '2026-06']);
    expect(months[0]).toMatchObject({ days: 2, demandDays: 2, offerDays: 0 });
    expect(months[0]!.consumptionKwh).toBeCloseTo(2876.8, 3);
    expect(months[1]).toMatchObject({ days: 1, offerDays: 1, coveragePct: 79.9 });
  });

  it('computes key figures and net over distributed days only', () => {
    const [month] = monthlyFigures([
      dailyBalance('2026-01-15', winter, 3456, 3456),
      dailyBalance(
        '2026-01-16',
        { ...winter, covered: null, fedIn: null, surplus: null },
        1536,
        3456,
      ),
    ]);
    expect(month).toMatchObject({ days: 2, distributedDays: 1, demandDays: 1, offerDays: 0 });
    expect(month!.consumptionKwh).toBeCloseTo(2876.8, 3);
    expect(month!.coveragePct).toBe(50.2);
    expect(month!.netKwh).toBeCloseTo(-616.4, 3);
  });
});

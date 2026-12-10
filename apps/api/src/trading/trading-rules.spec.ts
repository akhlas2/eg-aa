import { describe, expect, it } from 'vitest';
import { nextAction, type MarketView, type PositionView } from './trading-rules.js';

const now = Temporal.Instant.from('2026-12-10T11:00:00Z');
const planned: PositionView = {
  state: 'PLANNED',
  platformPositionId: null,
  quantityKwh: '250.000',
  submittedKwh: null,
};
const submitted: PositionView = {
  state: 'SUBMITTED',
  platformPositionId: 'p1',
  quantityKwh: '250.000',
  submittedKwh: '250.000',
};
const open: MarketView = { status: 'OPEN', closesAt: '2026-12-10T12:00:00Z' };
const closed: MarketView = { status: 'CLOSED', closesAt: '2026-12-10T10:00:00Z' };
const settled: MarketView = { status: 'SETTLED', closesAt: '2026-12-10T10:00:00Z' };

describe('nextAction', () => {
  it('submits a planned position while the market is open', () => {
    expect(nextAction(planned, open, now)).toEqual({ kind: 'submit' });
  });

  it('waits while the platform has no market for the day', () => {
    expect(nextAction(planned, null, now).kind).toBe('none');
  });

  it('corrects the quantity before close (course scenario: correction before market close)', () => {
    expect(nextAction({ ...submitted, quantityKwh: '300.000' }, open, now)).toEqual({
      kind: 'correct',
    });
  });

  it('only checks the status when nothing changed', () => {
    expect(nextAction(submitted, open, now)).toEqual({ kind: 'refresh' });
  });

  it('never corrects after close, even if the forecast changed (threat P5)', () => {
    expect(nextAction({ ...submitted, quantityKwh: '300.000' }, closed, now)).toEqual({
      kind: 'wait-settlement',
    });
    expect(
      nextAction(
        { ...submitted, quantityKwh: '300.000' },
        { ...open, closesAt: '2026-12-10T10:59:59Z' },
        now,
      ).kind,
    ).toBe('wait-settlement');
  });

  it('fetches the results once the market is settled', () => {
    expect(nextAction({ ...submitted, state: 'CLOSED' }, settled, now)).toEqual({
      kind: 'fetch-results',
    });
  });

  it('fails a position that missed the market close', () => {
    expect(nextAction(planned, closed, now).kind).toBe('fail');
  });

  it('does nothing for final positions and zero positions', () => {
    for (const state of ['SETTLED', 'REJECTED', 'FAILED', 'NOT_NEEDED'] as const) {
      expect(nextAction({ ...submitted, state }, open, now).kind).toBe('none');
    }
  });
});

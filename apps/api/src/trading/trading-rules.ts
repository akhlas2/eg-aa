import type { PositionState } from '../generated/prisma/client.js';

/** What the trading job does next for one position (pure, so every branch is testable). */
export type TradingAction =
  | { kind: 'none'; reason: string }
  | { kind: 'submit' }
  | { kind: 'correct' }
  | { kind: 'refresh' }
  | { kind: 'fetch-results' }
  | { kind: 'wait-settlement' }
  | { kind: 'fail'; reason: string };

export interface PositionView {
  state: PositionState;
  platformPositionId: string | null;
  quantityKwh: string;
  submittedKwh: string | null;
}

export interface MarketView {
  status: 'OPEN' | 'CLOSED' | 'SETTLED' | 'FAILED';
  closesAt: string;
}

const DONE: readonly PositionState[] = ['SETTLED', 'REJECTED', 'FAILED', 'NOT_NEEDED'];

/**
 * Decision table of the trading job (D16):
 * - before close: submit once, correct the quantity while it differs, otherwise check the status
 * - after close: never change anything (threat P5); fetch results once the market is settled
 */
export function nextAction(
  position: PositionView,
  market: MarketView | null,
  now: Temporal.Instant,
): TradingAction {
  if (DONE.includes(position.state))
    return { kind: 'none', reason: `position is ${position.state}` };
  if (!market) {
    return position.platformPositionId
      ? { kind: 'fail', reason: 'the platform no longer knows the market of this position' }
      : { kind: 'none', reason: 'no market for this delivery day yet' };
  }
  const open =
    market.status === 'OPEN' &&
    Temporal.Instant.compare(now, Temporal.Instant.from(market.closesAt)) < 0;
  if (open) {
    if (!position.platformPositionId) return { kind: 'submit' };
    if (
      position.submittedKwh === null ||
      Number(position.submittedKwh) !== Number(position.quantityKwh)
    )
      return { kind: 'correct' };
    return { kind: 'refresh' };
  }
  if (!position.platformPositionId)
    return {
      kind: 'fail',
      reason: `market ${market.status.toLowerCase()} before the position was submitted`,
    };
  if (market.status === 'SETTLED') return { kind: 'fetch-results' };
  if (market.status === 'FAILED') return { kind: 'fail', reason: 'market failed at the platform' };
  return { kind: 'wait-settlement' };
}

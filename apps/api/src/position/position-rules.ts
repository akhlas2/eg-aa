import type { PositionKind } from '@eg-aa/contracts';

export type PositionDecision =
  { kind: Exclude<PositionKind, 'NONE'>; quantityKwh: string } | { kind: 'NONE' };

/**
 * Course rule for the day-ahead position, based on the FORECAST net energy:
 * positive → offer, negative → demand, zero → no submission (status stays traceable).
 * The IMC contract allows at most 3 decimals (1 Wh); amounts are rounded half away from zero.
 * The quantity is a decimal string, so no floating-point value is sent to the platform.
 */
export function decidePosition(netKwh: number): PositionDecision {
  if (!Number.isFinite(netKwh)) {
    throw new RangeError('netKwh must be a finite number');
  }
  const wattHours = Math.sign(netKwh) * Math.round(Math.abs(netKwh) * 1000);
  if (wattHours === 0) {
    return { kind: 'NONE' };
  }
  return {
    kind: wattHours > 0 ? 'OFFER' : 'DEMAND',
    quantityKwh: (Math.abs(wattHours) / 1000).toFixed(3),
  };
}

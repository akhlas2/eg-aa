import { describe, expect, it } from 'vitest';
import { decidePosition } from './position-rules.js';

describe('decidePosition', () => {
  it('offers a forecast surplus', () => {
    expect(decidePosition(120.5)).toEqual({ kind: 'OFFER', quantityKwh: '120.500' });
  });

  it('requests a forecast deficit', () => {
    expect(decidePosition(-318.5)).toEqual({ kind: 'DEMAND', quantityKwh: '318.500' });
  });

  it('submits nothing for a zero position', () => {
    expect(decidePosition(0)).toEqual({ kind: 'NONE' });
  });

  it('treats less than half a watt-hour as zero', () => {
    expect(decidePosition(0.0004)).toEqual({ kind: 'NONE' });
    expect(decidePosition(-0.0004)).toEqual({ kind: 'NONE' });
  });

  it('rounds to 3 decimals, half away from zero', () => {
    expect(decidePosition(1.2345)).toEqual({ kind: 'OFFER', quantityKwh: '1.235' });
    expect(decidePosition(-1.2345)).toEqual({ kind: 'DEMAND', quantityKwh: '1.235' });
  });

  it('rejects invalid numbers', () => {
    expect(() => decidePosition(Number.NaN)).toThrow(RangeError);
  });
});

import { describe, expect, it } from 'vitest';
import { dayBoundsUtc, expectedIntervals } from './delivery-day.js';

describe('Vienna delivery days', () => {
  it('has 96 quarter-hours on a normal day', () => {
    expect(expectedIntervals('2026-10-23')).toBe(96);
  });

  it('has 92 quarter-hours when summer time starts', () => {
    expect(expectedIntervals('2026-03-29')).toBe(92);
  });

  it('has 100 quarter-hours when summer time ends', () => {
    expect(expectedIntervals('2026-10-25')).toBe(100);
  });

  it('converts day boundaries to UTC', () => {
    const { start, end } = dayBoundsUtc('2026-10-23');
    expect(start.toString()).toBe('2026-10-22T22:00:00Z');
    expect(end.toString()).toBe('2026-10-23T22:00:00Z');
  });

  it('handles the switch to winter time inside the day', () => {
    const { start, end } = dayBoundsUtc('2026-10-25');
    expect(start.toString()).toBe('2026-10-24T22:00:00Z');
    expect(end.toString()).toBe('2026-10-25T23:00:00Z');
  });
});

// Ported from eg-aa/backend/test_zeitstempel.py and test_data_quality.py.
import { describe, expect, it } from 'vitest';
import { checkCompleteness, checkIntervalEnds } from './timestamps.js';

/** Interval end timestamps: start + 15 min, start + 30 min, ... */
function intervalEnds(startUtc: string, count: number, offset = '+00:00'): string[] {
  const start = Temporal.Instant.from(startUtc);
  return Array.from({ length: count }, (_, i) => {
    const iso = start.add({ minutes: 15 * (i + 1) }).toString();
    return offset === 'Z' ? iso : iso.replace('Z', offset);
  });
}

describe('checkIntervalEnds', () => {
  const day = '2026-10-23';
  const values = intervalEnds('2026-10-22T22:00:00Z', 96);

  it('accepts a complete day', () => {
    const result = checkIntervalEnds(day, values);
    expect(result.complete).toBe(true);
    expect(result.missingIntervals).toBe(0);
  });

  it('detects a missing value', () => {
    const result = checkIntervalEnds(day, [...values.slice(0, 20), ...values.slice(21)]);
    expect(result.complete).toBe(false);
    expect(result.missingIntervals).toBe(1);
    expect(result.missing).toEqual(['2026-10-23T03:15:00Z']);
  });

  it('detects a duplicate value', () => {
    const result = checkIntervalEnds(day, [...values, values[10]!]);
    expect(result.complete).toBe(false);
    expect(result.duplicateTimestamps).toBe(1);
  });

  it('counts missing and duplicate separately', () => {
    const result = checkIntervalEnds(day, [
      ...values.slice(0, 20),
      ...values.slice(21),
      values[10]!,
    ]);
    expect(result.receivedValues).toBe(96);
    expect(result.complete).toBe(false);
    expect(result.missingIntervals).toBe(1);
    expect(result.duplicateTimestamps).toBe(1);
  });

  it('flags timestamps outside the day', () => {
    const result = checkIntervalEnds(day, [...values, '2026-10-24T00:15:00Z']);
    expect(result.unexpectedTimestamps).toBe(1);
    expect(result.complete).toBe(false);
  });

  it('handles the start of summer time (92 intervals)', () => {
    const result = checkIntervalEnds('2026-03-29', intervalEnds('2026-03-28T23:00:00Z', 92, 'Z'));
    expect(result.complete).toBe(true);
    expect(result.expectedIntervals).toBe(92);
  });

  it('handles the end of summer time (100 intervals)', () => {
    const result = checkIntervalEnds('2026-10-25', intervalEnds('2026-10-24T22:00:00Z', 100));
    expect(result.complete).toBe(true);
    expect(result.expectedIntervals).toBe(100);
  });
});

describe('checkCompleteness', () => {
  it('accepts a normal day with 96 values', () => {
    const result = checkCompleteness('2026-10-23', 96);
    expect(result.expectedIntervals).toBe(96);
    expect(result.complete).toBe(true);
  });

  it('expects 92 values when summer time starts', () => {
    expect(checkCompleteness('2026-03-29', 92).complete).toBe(true);
  });

  it('expects 100 values when summer time ends', () => {
    expect(checkCompleteness('2026-10-25', 100).complete).toBe(true);
  });

  it('reports missing values', () => {
    const result = checkCompleteness('2026-10-23', 80);
    expect(result.missingValues).toBe(16);
    expect(result.status).toBe('incomplete');
  });

  it('reports too many values', () => {
    expect(checkCompleteness('2026-10-23', 98).status).toBe('too_many_values');
  });

  it('rejects negative counts', () => {
    expect(() => checkCompleteness('2026-10-23', -1)).toThrow(RangeError);
  });
});

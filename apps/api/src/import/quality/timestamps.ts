// Ported from eg-aa/backend/data_quality.py (prototype by the team).
import {
  dayBoundsUtc,
  expectedIntervals,
  INTERVAL_MINUTES,
  toPlainDate,
} from '../../common/delivery-day.js';

export interface IntervalEndCheck {
  day: string;
  expectedIntervals: number;
  receivedValues: number;
  uniqueTimestamps: number;
  missingIntervals: number;
  duplicateTimestamps: number;
  unexpectedTimestamps: number;
  complete: boolean;
  missing: string[];
}

/**
 * Checks the 15-minute interval END timestamps of one series for one Vienna day
 * (the format the prototype observed in OctoMesh `simple` rows).
 * Missing, duplicate and out-of-day timestamps are counted separately.
 */
export function checkIntervalEnds(
  day: Temporal.PlainDate | string,
  timestamps: readonly string[],
): IntervalEndCheck {
  const date = toPlainDate(day);
  const { start, end } = dayBoundsUtc(date);

  const expected = new Set<string>();
  for (
    let t = start.add({ minutes: INTERVAL_MINUTES });
    Temporal.Instant.compare(t, end) <= 0;
    t = t.add({ minutes: INTERVAL_MINUTES })
  ) {
    expected.add(t.toString());
  }

  // Normalise any offset notation (Z, +00:00, +01:00) to one canonical UTC string.
  const received = timestamps.map((ts) => Temporal.Instant.from(ts).toString());
  const unique = new Set(received);

  const missing = [...expected].filter((t) => !unique.has(t)).sort();
  const unexpected = [...unique].filter((t) => !expected.has(t));
  const duplicates = received.length - unique.size;

  return {
    day: date.toString(),
    expectedIntervals: expected.size,
    receivedValues: received.length,
    uniqueTimestamps: unique.size,
    missingIntervals: missing.length,
    duplicateTimestamps: duplicates,
    unexpectedTimestamps: unexpected.length,
    complete: missing.length === 0 && unexpected.length === 0 && duplicates === 0,
    missing,
  };
}

export type CompletenessStatus = 'complete' | 'incomplete' | 'too_many_values';

export interface CompletenessCheck {
  day: string;
  expectedIntervals: number;
  receivedValues: number;
  missingValues: number;
  complete: boolean;
  coveragePercent: number;
  status: CompletenessStatus;
}

/** Quick check based on the number of values only (e.g. from an aggregated COUNT). */
export function checkCompleteness(
  day: Temporal.PlainDate | string,
  receivedValues: number,
): CompletenessCheck {
  if (!Number.isInteger(receivedValues) || receivedValues < 0) {
    throw new RangeError('receivedValues must be a non-negative integer');
  }
  const date = toPlainDate(day);
  const expected = expectedIntervals(date);
  return {
    day: date.toString(),
    expectedIntervals: expected,
    receivedValues,
    missingValues: Math.max(0, expected - receivedValues),
    complete: receivedValues === expected,
    coveragePercent: Math.round(Math.min((receivedValues / expected) * 100, 100) * 100) / 100,
    status:
      receivedValues === expected
        ? 'complete'
        : receivedValues < expected
          ? 'incomplete'
          : 'too_many_values',
  };
}

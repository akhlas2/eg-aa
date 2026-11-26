import type { DayImportStats } from '@eg-aa/contracts';
import { dayBoundsUtc, INTERVAL_MINUTES, toPlainDate } from '../common/delivery-day.js';
import { checkIntervalEnds } from './quality/timestamps.js';

/** A row as delivered by DAY_ROWS_QUERY. */
export interface OctoRow {
  rtId: string;
  timestamp: string;
  cells: { items: { attributePath: string; value: unknown }[] };
}

/** OctoMesh/EDA data quality: L1 measured, L2 interpolated, L3 estimated, MANUAL corrected by hand. */
export type DataQuality = 'L1' | 'L2' | 'L3' | 'MANUAL';

export interface ExistingReading {
  revision: number;
  /** kWh with 6 decimals, as stored */
  kwh: string;
  quality: DataQuality;
}

export interface ReadingInsert {
  seriesId: string;
  intervalStart: Date;
  intervalEnd: Date;
  kwh: string;
  quality: DataQuality;
  revision: number;
}

export type { DayImportStats };

/** Key of one quarter-hour of one register. */
export function readingKey(seriesId: string, intervalStart: Temporal.Instant | Date): string {
  const instant =
    intervalStart instanceof Date
      ? Temporal.Instant.fromEpochMilliseconds(intervalStart.getTime())
      : intervalStart;
  return `${seriesId}|${instant.toString()}`;
}

function cell(row: OctoRow, path: string): unknown {
  return row.cells.items.find((c) => c.attributePath === path)?.value;
}

function toKwh(value: unknown): string | undefined {
  const n = typeof value === 'number' ? value : typeof value === 'string' ? Number(value) : NaN;
  return Number.isFinite(n) && n >= 0 ? n.toFixed(6) : undefined;
}

function toQuality(value: unknown): DataQuality | undefined {
  if (typeof value !== 'string') return undefined;
  const upper = value.toUpperCase();
  return upper === 'L1' || upper === 'L2' || upper === 'L3' || upper === 'MANUAL'
    ? upper
    : undefined;
}

function isKwh(unit: unknown): boolean {
  return typeof unit === 'string' && unit.toLowerCase() === 'kwh';
}

function toInstant(value: unknown): Temporal.Instant | undefined {
  if (typeof value !== 'string') return undefined;
  try {
    return Temporal.Instant.from(value);
  } catch {
    return undefined;
  }
}

/**
 * Decides what to store for one Vienna day. Pure function, so every rule is unit-tested:
 * - missing/invalid value, unit not kWh, unknown quality → rejected as invalid
 * - unknown register (anchor not synced)   → rejected and counted
 * - row outside the day or not 15 minutes  → rejected and counted
 * - same quarter-hour twice in the delivery → stored once, counted as duplicate
 * - already stored, same value and quality  → nothing to do (idempotent re-import)
 * - value or quality changed               → new row with revision + 1 (correction),
 *   e.g. an L3 estimate later replaced by an L1 measurement
 * - gaps per register                       → counted via checkIntervalEnds()
 */
export function planReadings(input: {
  day: Temporal.PlainDate | string;
  rows: readonly OctoRow[];
  seriesIdByRtId: ReadonlyMap<string, string>;
  existing: ReadonlyMap<string, ExistingReading>;
}): { inserts: ReadingInsert[]; stats: DayImportStats } {
  const day = toPlainDate(input.day);
  const { start: dayStart, end: dayEnd } = dayBoundsUtc(day);
  const inserts: ReadingInsert[] = [];
  const seen = new Set<string>();
  const endsByRtId = new Map<string, string[]>();
  const stats: DayImportStats = {
    day: day.toString(),
    rowsReceived: input.rows.length,
    inserted: 0,
    corrections: 0,
    unchanged: 0,
    duplicateRows: 0,
    unknownSeries: 0,
    outsideDay: 0,
    invalidRows: 0,
    seriesChecked: input.seriesIdByRtId.size,
    seriesComplete: 0,
    missingIntervals: 0,
    seriesWithGaps: [],
  };

  for (const row of input.rows) {
    const start = toInstant(cell(row, 'window_start'));
    const end = toInstant(row.timestamp);
    const kwh = toKwh(cell(row, 'Amount.Value'));
    const quality = toQuality(cell(row, 'DataQuality'));
    if (!start || !end || kwh === undefined || !quality || !isKwh(cell(row, 'Amount.Unit'))) {
      stats.invalidRows++;
      continue;
    }
    const seriesId = input.seriesIdByRtId.get(row.rtId);
    if (!seriesId) {
      stats.unknownSeries++;
      continue;
    }
    const inDay =
      Temporal.Instant.compare(start, dayStart) >= 0 && Temporal.Instant.compare(start, dayEnd) < 0;
    const isQuarterHour = start.until(end).total({ unit: 'minutes' }) === INTERVAL_MINUTES;
    if (!inDay || !isQuarterHour) {
      stats.outsideDay++;
      continue;
    }

    const key = readingKey(seriesId, start);
    if (seen.has(key)) {
      stats.duplicateRows++;
      continue;
    }
    seen.add(key);
    endsByRtId.set(row.rtId, [...(endsByRtId.get(row.rtId) ?? []), end.toString()]);

    const stored = input.existing.get(key);
    if (stored && stored.kwh === kwh && stored.quality === quality) {
      stats.unchanged++;
      continue;
    }
    inserts.push({
      seriesId,
      intervalStart: new Date(start.epochMilliseconds),
      intervalEnd: new Date(end.epochMilliseconds),
      kwh,
      quality,
      revision: stored ? stored.revision + 1 : 0,
    });
    if (stored) {
      stats.corrections++;
    } else {
      stats.inserted++;
    }
  }

  for (const rtId of input.seriesIdByRtId.keys()) {
    const check = checkIntervalEnds(day, endsByRtId.get(rtId) ?? []);
    if (check.missingIntervals === 0) {
      stats.seriesComplete++;
    } else {
      stats.missingIntervals += check.missingIntervals;
      stats.seriesWithGaps.push({ octoRtId: rtId, missing: check.missingIntervals });
    }
  }
  return { inserts, stats };
}

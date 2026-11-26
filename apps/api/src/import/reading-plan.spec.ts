import { describe, expect, it } from 'vitest';
import { planReadings, readingKey, type OctoRow } from './reading-plan.js';

// Shaped like real DAY_ROWS_QUERY rows: timestamp = interval end, window_start = interval start.
function row(
  rtId: string,
  startIso: string,
  kwh: unknown,
  { quality = 'L1', unit = 'KWh' }: { quality?: string; unit?: string } = {},
): OctoRow {
  const start = Temporal.Instant.from(startIso);
  return {
    rtId,
    timestamp: start.add({ minutes: 15 }).toString(),
    cells: {
      items: [
        { attributePath: 'Amount.Value', value: kwh },
        { attributePath: 'Amount.Unit', value: unit },
        { attributePath: 'DataQuality', value: quality },
        { attributePath: 'window_start', value: start.toString() },
      ],
    },
  };
}

/** Every quarter-hour of a Vienna day for one anchor. */
function fullDay(rtId: string, firstStartUtc: string, count: number, kwh = 0.084443): OctoRow[] {
  const first = Temporal.Instant.from(firstStartUtc);
  return Array.from({ length: count }, (_, i) =>
    row(rtId, first.add({ minutes: 15 * i }).toString(), kwh),
  );
}

const DAY = '2026-10-23'; // 96 quarter-hours, starts 2026-10-22T22:00Z
const series = new Map([
  ['anchor-a', 'series-a'],
  ['anchor-b', 'series-b'],
]);
const noneStored = new Map();

describe('planReadings', () => {
  it('stores a complete day for every register', () => {
    const rows = [
      ...fullDay('anchor-a', '2026-10-22T22:00:00Z', 96),
      ...fullDay('anchor-b', '2026-10-22T22:00:00Z', 96),
    ];
    const { inserts, stats } = planReadings({
      day: DAY,
      rows,
      seriesIdByRtId: series,
      existing: noneStored,
    });
    expect(inserts).toHaveLength(192);
    expect(inserts[0]).toMatchObject({ seriesId: 'series-a', kwh: '0.084443', revision: 0 });
    expect(stats).toMatchObject({ inserted: 192, seriesComplete: 2, missingIntervals: 0 });
  });

  it('changes nothing when the same day is imported again', () => {
    const rows = fullDay('anchor-a', '2026-10-22T22:00:00Z', 96);
    const first = planReadings({ day: DAY, rows, seriesIdByRtId: series, existing: noneStored });
    const stored = new Map(
      first.inserts.map((r) => [
        readingKey(r.seriesId, r.intervalStart),
        { revision: 0, kwh: r.kwh, quality: r.quality },
      ]),
    );
    const again = planReadings({ day: DAY, rows, seriesIdByRtId: series, existing: stored });
    expect(again.inserts).toHaveLength(0);
    expect(again.stats.unchanged).toBe(96);
  });

  it('stores a changed value as a correction with a higher revision', () => {
    const start = '2026-10-23T08:00:00Z';
    const key = readingKey('series-a', Temporal.Instant.from(start));
    const { inserts, stats } = planReadings({
      day: DAY,
      rows: [row('anchor-a', start, 0.5)],
      seriesIdByRtId: series,
      existing: new Map([[key, { revision: 0, kwh: '0.084443', quality: 'L1' as const }]]),
    });
    expect(inserts).toEqual([expect.objectContaining({ kwh: '0.500000', revision: 1 })]);
    expect(stats.corrections).toBe(1);
  });

  it('treats a quality upgrade with the same value as a correction', () => {
    const start = '2026-10-23T08:00:00Z';
    const key = readingKey('series-a', Temporal.Instant.from(start));
    const { inserts, stats } = planReadings({
      day: DAY,
      rows: [row('anchor-a', start, 0.084443, { quality: 'L1' })],
      seriesIdByRtId: series,
      existing: new Map([[key, { revision: 0, kwh: '0.084443', quality: 'L3' as const }]]),
    });
    expect(inserts).toEqual([expect.objectContaining({ quality: 'L1', revision: 1 })]);
    expect(stats.corrections).toBe(1);
  });

  it('keeps the quality level and rejects unknown quality or other units', () => {
    const { inserts, stats } = planReadings({
      day: DAY,
      rows: [
        row('anchor-a', '2026-10-23T08:00:00Z', 0.1, { quality: 'L2' }),
        row('anchor-a', '2026-10-23T08:15:00Z', 0.1, { quality: 'Manual' }),
        row('anchor-a', '2026-10-23T08:30:00Z', 0.1, { quality: 'X9' }),
        row('anchor-a', '2026-10-23T08:45:00Z', 0.1, { unit: 'Wh' }),
      ],
      seriesIdByRtId: series,
      existing: noneStored,
    });
    expect(inserts.map((r) => r.quality)).toEqual(['L2', 'MANUAL']);
    expect(stats.invalidRows).toBe(2);
  });

  it('counts a quarter-hour delivered twice only once', () => {
    const rows = [
      ...fullDay('anchor-a', '2026-10-22T22:00:00Z', 96),
      row('anchor-a', '2026-10-23T08:00:00Z', 0.1),
    ];
    const { inserts, stats } = planReadings({
      day: DAY,
      rows,
      seriesIdByRtId: series,
      existing: noneStored,
    });
    expect(inserts.filter((r) => r.seriesId === 'series-a')).toHaveLength(96);
    expect(stats.duplicateRows).toBe(1);
  });

  it('rejects rows of unknown registers', () => {
    const { inserts, stats } = planReadings({
      day: DAY,
      rows: [row('anchor-unknown', '2026-10-23T08:00:00Z', 0.1)],
      seriesIdByRtId: series,
      existing: noneStored,
    });
    expect(inserts).toHaveLength(0);
    expect(stats.unknownSeries).toBe(1);
  });

  it('rejects rows outside the day and invalid values', () => {
    const { inserts, stats } = planReadings({
      day: DAY,
      rows: [
        row('anchor-a', '2026-10-23T22:00:00Z', 0.1), // first quarter-hour of the next day
        row('anchor-a', '2026-10-23T08:00:00Z', 'not a number'),
        row('anchor-a', '2026-10-23T08:15:00Z', -1),
      ],
      seriesIdByRtId: series,
      existing: noneStored,
    });
    expect(inserts).toHaveLength(0);
    expect(stats).toMatchObject({ outsideDay: 1, invalidRows: 2 });
  });

  it('reports gaps per register, including registers without any rows', () => {
    const rows = fullDay('anchor-a', '2026-10-22T22:00:00Z', 96).filter((_, i) => i !== 40);
    const { stats } = planReadings({
      day: DAY,
      rows,
      seriesIdByRtId: series,
      existing: noneStored,
    });
    expect(stats.seriesWithGaps).toEqual([
      { octoRtId: 'anchor-a', missing: 1 },
      { octoRtId: 'anchor-b', missing: 96 },
    ]);
    expect(stats.missingIntervals).toBe(97);
  });

  it('handles the 100 quarter-hours of the day summer time ends', () => {
    const rows = fullDay('anchor-a', '2026-10-24T22:00:00Z', 100);
    const { stats } = planReadings({
      day: '2026-10-25',
      rows,
      seriesIdByRtId: new Map([['anchor-a', 'series-a']]),
      existing: noneStored,
    });
    expect(stats).toMatchObject({ inserted: 100, seriesComplete: 1, missingIntervals: 0 });
  });
});

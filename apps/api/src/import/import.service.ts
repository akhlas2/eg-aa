import { Injectable, Logger } from '@nestjs/common';
import { AggregationService } from '../aggregation/aggregation.service.js';
import { dayBoundsUtc, toPlainDate, viennaToday } from '../common/delivery-day.js';
import { PrismaService } from '../prisma/prisma.service.js';
import { MeterPointSyncService } from './meter-point-sync.service.js';
import { groupMeterSeries, type MeterSeriesResponse } from './octomesh/meter-series.js';
import { OctoMeshClient } from './octomesh/octomesh.client.js';
import { ARCHIVE_15MIN, DAY_ROWS_QUERY, METER_SERIES_QUERY } from './octomesh/queries.js';
import {
  planReadings,
  readingKey,
  type DayImportStats,
  type ExistingReading,
  type OctoRow,
} from './reading-plan.js';

export interface ConnectionCheck {
  tenant: string;
  meterPoints: number;
  consumers: number;
  producers: number;
  series: number;
  seriesPerRegister: Record<string, number>;
}

interface DayRowsResponse {
  streamData: {
    transientStreamDataQuery: {
      simple: {
        items: {
          rows: {
            totalCount: number;
            pageInfo: { hasNextPage: boolean; endCursor?: string | null };
            items: OctoRow[];
          };
        }[];
      };
    };
  };
}

const PAGE_SIZE = 1000;

/**
 * Imports metering points and 15-minute readings of Vienna days from OctoMesh,
 * validates them and stores them idempotently (see planReadings for the rules).
 */
@Injectable()
export class ImportService {
  private readonly logger = new Logger(ImportService.name);

  constructor(
    private readonly octoMesh: OctoMeshClient,
    private readonly prisma: PrismaService,
    private readonly meterPoints: MeterPointSyncService,
    private readonly aggregation: AggregationService,
  ) {}

  /** Logs in and lists the metering points; reports counts only (no metering-point numbers). */
  async checkConnection(): Promise<ConnectionCheck> {
    const meterPoints = groupMeterSeries(
      await this.octoMesh.query<MeterSeriesResponse>(METER_SERIES_QUERY),
    );
    const seriesPerRegister: Record<string, number> = {};
    for (const series of meterPoints.flatMap((m) => m.series)) {
      seriesPerRegister[series.obisCode] = (seriesPerRegister[series.obisCode] ?? 0) + 1;
    }
    return {
      tenant: this.octoMesh.tenant,
      meterPoints: meterPoints.length,
      consumers: meterPoints.filter((m) => m.kind === 'CONSUMER').length,
      producers: meterPoints.filter((m) => m.kind === 'PRODUCER').length,
      series: meterPoints.reduce((sum, m) => sum + m.series.length, 0),
      seriesPerRegister,
    };
  }

  async syncMeterPoints(): Promise<Map<string, string>> {
    return this.meterPoints.sync();
  }

  /** Imports one day (syncs metering points first). Safe to rerun. */
  async importDay(day: Temporal.PlainDate | string): Promise<DayImportStats> {
    const seriesIdByRtId = await this.meterPoints.sync();
    return this.importDayWith(toPlainDate(day), seriesIdByRtId, 'import-readings');
  }

  /** Imports every day from `from` to `to` (inclusive), one after the other. */
  async importRange(
    from: Temporal.PlainDate | string,
    to: Temporal.PlainDate | string,
  ): Promise<DayImportStats[]> {
    const first = toPlainDate(from);
    const last = toPlainDate(to);
    if (Temporal.PlainDate.compare(first, last) > 0) {
      throw new RangeError(`"from" (${first}) is after "to" (${last})`);
    }
    const seriesIdByRtId = await this.meterPoints.sync();
    const results: DayImportStats[] = [];
    for (let day = first; Temporal.PlainDate.compare(day, last) <= 0; day = day.add({ days: 1 })) {
      results.push(await this.importDayWith(day, seriesIdByRtId, 'backfill-readings'));
    }
    return results;
  }

  /**
   * Re-imports only the days between `from` (default: first day with data) and `to` (default:
   * yesterday) that are missing, incomplete or not yet distributed. Safe to rerun.
   */
  async fillGaps(
    from?: Temporal.PlainDate,
    to?: Temporal.PlainDate,
  ): Promise<{ checked: number; refetched: string[]; stillIncomplete: string[] }> {
    const range = await this.aggregation.dataRange();
    const first = from ?? (range.from ? toPlainDate(range.from) : undefined);
    if (!first) throw new Error('Nothing imported yet: run data:history first');
    const last = to ?? viennaToday(-1);
    const completeDays = async () =>
      new Set(
        (await this.aggregation.dailyBalances(first, last))
          .filter((d) => d.distributed && d.completenessPct >= 100)
          .map((d) => d.day),
      );

    const complete = await completeDays();
    const gaps: string[] = [];
    let checked = 0;
    for (let day = first; Temporal.PlainDate.compare(day, last) <= 0; day = day.add({ days: 1 })) {
      checked++;
      if (!complete.has(day.toString())) gaps.push(day.toString());
    }
    if (gaps.length > 0) {
      const seriesIdByRtId = await this.meterPoints.sync();
      for (const day of gaps) {
        await this.importDayWith(toPlainDate(day), seriesIdByRtId, 'backfill-readings');
      }
    }
    const nowComplete = await completeDays();
    return {
      checked,
      refetched: gaps,
      stillIncomplete: gaps.filter((d) => !nowComplete.has(d)),
    };
  }

  private async importDayWith(
    day: Temporal.PlainDate,
    seriesIdByRtId: Map<string, string>,
    job: string,
  ): Promise<DayImportStats> {
    const run = await this.prisma.importRun.create({
      data: { job, deliveryDay: new Date(`${day.toString()}T00:00:00Z`), status: 'RUNNING' },
    });
    try {
      const rows = await this.fetchDayRows(day, [...seriesIdByRtId.keys()]);
      const existing = await this.loadExisting(day);
      const { inserts, stats } = planReadings({ day, rows, seriesIdByRtId, existing });

      if (inserts.length > 0) {
        await this.prisma.reading.createMany({
          data: inserts.map((r) => ({ ...r, importRunId: run.id })),
          skipDuplicates: true,
        });
      }
      // daily balance component: keep the day's totals in step with its readings
      await this.aggregation.refreshDay(day);
      await this.prisma.importRun.update({
        where: { id: run.id },
        data: { status: 'SUCCEEDED', finishedAt: new Date(), stats: { ...stats } },
      });
      const { seriesWithGaps: _gaps, ...summary } = stats;
      this.logger.log(summary, 'day imported');
      return stats;
    } catch (error) {
      await this.prisma.importRun.update({
        where: { id: run.id },
        data: {
          status: 'FAILED',
          finishedAt: new Date(),
          error: error instanceof Error ? error.message : String(error),
        },
      });
      throw error;
    }
  }

  /** All rows of one day for the given anchors, page by page in a fixed sort order. */
  private async fetchDayRows(day: Temporal.PlainDate, anchors: string[]): Promise<OctoRow[]> {
    const { start, end } = dayBoundsUtc(day);
    const rows: OctoRow[] = [];
    let after: string | undefined;
    for (;;) {
      const data = await this.octoMesh.query<DayRowsResponse>(DAY_ROWS_QUERY, {
        archive: ARCHIVE_15MIN,
        anchors,
        from: start.toString(),
        to: end.toString(),
        first: PAGE_SIZE,
        after,
      });
      const page = data.streamData.transientStreamDataQuery.simple.items[0]?.rows;
      if (!page) break;
      rows.push(...page.items);
      if (!page.pageInfo.hasNextPage || !page.pageInfo.endCursor) break;
      after = page.pageInfo.endCursor;
    }
    return rows;
  }

  /** Latest stored revision per quarter-hour of the day. */
  private async loadExisting(day: Temporal.PlainDate): Promise<Map<string, ExistingReading>> {
    const { start, end } = dayBoundsUtc(day);
    const stored = await this.prisma.reading.findMany({
      where: {
        intervalStart: {
          gte: new Date(start.epochMilliseconds),
          lt: new Date(end.epochMilliseconds),
        },
      },
      select: { seriesId: true, intervalStart: true, kwh: true, quality: true, revision: true },
      orderBy: { revision: 'asc' },
    });
    const latest = new Map<string, ExistingReading>();
    for (const r of stored) {
      latest.set(readingKey(r.seriesId, r.intervalStart), {
        revision: r.revision,
        kwh: r.kwh.toFixed(6),
        quality: r.quality,
      });
    }
    return latest;
  }
}

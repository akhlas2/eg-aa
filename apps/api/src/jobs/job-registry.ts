import { Injectable, Logger } from '@nestjs/common';
import { AggregationService } from '../aggregation/aggregation.service.js';
import { toPlainDate, viennaToday } from '../common/delivery-day.js';
import { ImportService } from '../import/import.service.js';
import { PositionService } from '../position/position.service.js';
import { TradingService } from '../trading/trading.service.js';

type JobHandler = (args: readonly string[]) => Promise<void>;

/**
 * Jobs started by Kubernetes CronJobs or by hand: `node dist/job.js <name> [arguments]`.
 * Every job must be safe to rerun: running it twice for the same day changes nothing.
 */
@Injectable()
export class JobRegistry {
  private readonly logger = new Logger(JobRegistry.name);
  private readonly jobs: Record<string, JobHandler>;

  constructor(
    importService: ImportService,
    positions: PositionService,
    aggregation: AggregationService,
    trading: TradingService,
  ) {
    const dayOr = (arg: string | undefined, fallback: Temporal.PlainDate) =>
      arg ? toPlainDate(arg) : fallback;

    this.jobs = {
      // <from> [to]: recompute daily totals from stored readings (no OctoMesh call)
      'aggregate-days': async ([from, to]) => {
        if (!from) throw new Error('usage: aggregate-days <YYYY-MM-DD> [YYYY-MM-DD]');
        await aggregation.refreshRange(toPlainDate(from), dayOr(to, viennaToday(-1)));
      },
      // does the OctoMesh login work, and what does the tenant contain?
      'octomesh-check': async () => {
        this.logger.log(await importService.checkConnection(), 'OctoMesh connection OK');
      },
      'sync-meter-points': async () => {
        await importService.syncMeterPoints();
      },
      // [YYYY-MM-DD], default yesterday; scheduled after OctoMesh's distribution run (20:00 UTC)
      'import-readings': async ([day]) => {
        await importService.importDay(dayOr(day, viennaToday(-1)));
      },
      // <from> [to]: a range of days, e.g. the history before the daily job was running
      'backfill-readings': async ([from, to]) => {
        if (!from) throw new Error('usage: backfill-readings <YYYY-MM-DD> [YYYY-MM-DD]');
        const days = await importService.importRange(toPlainDate(from), dayOr(to, viennaToday(-1)));
        this.logger.log(
          {
            days: days.length,
            inserted: days.reduce((n, d) => n + d.inserted, 0),
            corrections: days.reduce((n, d) => n + d.corrections, 0),
            daysWithGaps: days.filter((d) => d.missingIntervals > 0).map((d) => d.day),
          },
          'backfill finished',
        );
      },
      // [from] [to]: re-import only days that are missing, incomplete or not yet distributed.
      // The first history day stays incomplete (OctoMesh has no more data for it); the latest
      // day completes after the distribution at 20:00 UTC on the following day.
      'fill-gaps': async ([from, to]) => {
        const result = await importService.fillGaps(
          from ? toPlainDate(from) : undefined,
          to ? toPlainDate(to) : undefined,
        );
        this.logger.log(result, 'fill-gaps finished');
      },
      // [YYYY-MM-DD], default tomorrow: forecast from AIT (or the marked fallback) and the
      // position of the day; holds the AIT key only (D16, D21). Rerun to correct before close.
      'forecast-position': async ([day]) => {
        await positions.prepare(dayOr(day, viennaToday(1)));
      },
      // [YYYY-MM-DD], default every open position: submit, correct before close, fetch the
      // results after settlement; holds the IMC key only (D21). Safe to run every few minutes.
      trading: ([day]) => trading.run(day ? toPlainDate(day) : undefined),
    };
  }

  names(): string[] {
    return Object.keys(this.jobs);
  }

  async run(name: string | undefined, args: readonly string[]): Promise<void> {
    const job = name ? this.jobs[name] : undefined;
    if (!job) {
      throw new Error(`Unknown job "${name ?? ''}". Available: ${this.names().join(', ')}`);
    }
    await job(args);
  }
}

import { Injectable, Logger } from '@nestjs/common';
import type {
  DailyBalanceDto,
  DataRangeDto,
  MonthlyFiguresDto,
  ProfilePointDto,
} from '@eg-aa/contracts';
import {
  COMMUNITY_TIME_ZONE,
  dayBoundsUtc,
  expectedIntervals,
  toPlainDate,
} from '../common/delivery-day.js';
import { PrismaService } from '../prisma/prisma.service.js';
import { dailyBalance, monthlyFigures, OBIS, type RegisterTotals } from './balance.js';

interface DailyRow {
  day: Date;
  consumption: number | null;
  production: number | null;
  covered: number | null;
  fed_in: number | null;
  surplus: number | null;
  value_count: number;
}

interface ProfileRow {
  start: Date;
  consumption: number | null;
  production: number | null;
  covered: number | null;
  surplus: number | null;
}

const num = (value: number | null) => Number(value ?? 0);
const nullable = (value: number | null) => (value === null ? null : Number(value));
const kwh = (value: number | null) => Math.round(num(value) * 1000) / 1000;

/**
 * Daily balance component (Labor 4a): community totals per day and register,
 * daily balance, monthly key figures and 15-minute profiles.
 */
@Injectable()
export class AggregationService {
  private readonly logger = new Logger(AggregationService.name);

  constructor(private readonly prisma: PrismaService) {}

  /** Recomputes the totals of one day from the latest revision of every quarter-hour. */
  async refreshDay(day: Temporal.PlainDate | string): Promise<void> {
    const date = toPlainDate(day);
    const { start, end } = dayBoundsUtc(date);
    await this.prisma.$executeRaw`
      insert into daily_total (day, obis_code, kwh, value_count, billable_count, updated_at)
      select ${date.toString()}::date, s.obis_code, sum(l.kwh), count(*)::int,
             (count(*) filter (where l.quality in ('L1', 'L2')))::int, now()
      from (
        select distinct on (series_id, interval_start) series_id, interval_start, kwh, quality
        from reading
        where interval_start >= ${new Date(start.epochMilliseconds)}
          and interval_start < ${new Date(end.epochMilliseconds)}
        order by series_id, interval_start, revision desc
      ) l
      join meter_series s on s.id = l.series_id
      group by s.obis_code
      on conflict (day, obis_code) do update
        set kwh = excluded.kwh, value_count = excluded.value_count,
            billable_count = excluded.billable_count, updated_at = excluded.updated_at`;
  }

  /** Recomputes every day from `from` to `to` (inclusive). Safe to rerun. */
  async refreshRange(from: Temporal.PlainDate, to: Temporal.PlainDate): Promise<number> {
    let days = 0;
    for (let day = from; Temporal.PlainDate.compare(day, to) <= 0; day = day.add({ days: 1 })) {
      await this.refreshDay(day);
      days++;
    }
    this.logger.log({ from: from.toString(), to: to.toString(), days }, 'daily totals refreshed');
    return days;
  }

  /** Daily balance for every day with data in the range. */
  async dailyBalances(
    from: Temporal.PlainDate,
    to: Temporal.PlainDate,
  ): Promise<DailyBalanceDto[]> {
    const rows = await this.prisma.$queryRaw<DailyRow[]>`
      select day,
             sum(kwh) filter (where obis_code = ${OBIS.consumption})::float8 as consumption,
             sum(kwh) filter (where obis_code = ${OBIS.production})::float8  as production,
             sum(kwh) filter (where obis_code = ${OBIS.covered})::float8     as covered,
             sum(kwh) filter (where obis_code = ${OBIS.fedIn})::float8       as fed_in,
             sum(kwh) filter (where obis_code = ${OBIS.surplus})::float8     as surplus,
             sum(value_count)::int as value_count
      from daily_total
      where day between ${from.toString()}::date and ${to.toString()}::date
      group by day
      order by day`;
    const seriesCount = await this.prisma.meterSeries.count();

    return rows.map((row) => {
      const day = row.day.toISOString().slice(0, 10);
      const totals: RegisterTotals = {
        consumption: num(row.consumption),
        production: num(row.production),
        covered: nullable(row.covered),
        fedIn: nullable(row.fed_in),
        surplus: nullable(row.surplus),
      };
      return dailyBalance(day, totals, row.value_count, seriesCount * expectedIntervals(day));
    });
  }

  async monthly(from: Temporal.PlainDate, to: Temporal.PlainDate): Promise<MonthlyFiguresDto[]> {
    return monthlyFigures(await this.dailyBalances(from, to));
  }

  /** Community consumption, production, covered and surplus per quarter-hour of one day. */
  async dayProfile(day: Temporal.PlainDate): Promise<ProfilePointDto[]> {
    const { start, end } = dayBoundsUtc(day);
    const rows = await this.prisma.$queryRaw<ProfileRow[]>`
      with latest as (
        select distinct on (series_id, interval_start) series_id, interval_start, kwh
        from reading
        where interval_start >= ${new Date(start.epochMilliseconds)}
          and interval_start < ${new Date(end.epochMilliseconds)}
        order by series_id, interval_start, revision desc
      )
      select l.interval_start as start,
             sum(l.kwh) filter (where s.obis_code = ${OBIS.consumption})::float8 as consumption,
             sum(l.kwh) filter (where s.obis_code = ${OBIS.production})::float8  as production,
             sum(l.kwh) filter (where s.obis_code = ${OBIS.covered})::float8     as covered,
             sum(l.kwh) filter (where s.obis_code = ${OBIS.surplus})::float8     as surplus
      from latest l
      join meter_series s on s.id = l.series_id
      group by l.interval_start
      order by l.interval_start`;

    return rows.map((row) => {
      const instant = Temporal.Instant.fromEpochMilliseconds(row.start.getTime());
      const local = instant.toZonedDateTimeISO(COMMUNITY_TIME_ZONE);
      return {
        start: instant.toString(),
        time: local.toPlainTime().toString({ smallestUnit: 'minute' }),
        consumptionKwh: kwh(row.consumption),
        productionKwh: kwh(row.production),
        coveredKwh: kwh(row.covered),
        surplusKwh: kwh(row.surplus),
      };
    });
  }

  /** First and last day with totals, for default ranges in the dashboard. */
  async dataRange(): Promise<DataRangeDto> {
    const [row] = await this.prisma.$queryRaw<{ min: Date | null; max: Date | null }[]>`
      select min(day) as min, max(day) as max from daily_total`;
    return {
      from: row?.min ? row.min.toISOString().slice(0, 10) : null,
      to: row?.max ? row.max.toISOString().slice(0, 10) : null,
    };
  }
}

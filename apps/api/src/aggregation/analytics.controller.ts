import { BadRequestException, Controller, Get, Query } from '@nestjs/common';
import { ApiTags } from '@nestjs/swagger';
import type {
  DailyBalanceDto,
  DataRangeDto,
  MonthlyFiguresDto,
  ProfilePointDto,
} from '@eg-aa/contracts';
import { Roles } from '../auth/auth.decorators.js';
import { Role } from '../auth/auth-user.js';
import { toPlainDate, viennaToday } from '../common/delivery-day.js';
import { AggregationService } from './aggregation.service.js';

const MAX_DAYS = 800;

function parseDay(value: string | undefined, name: string): Temporal.PlainDate | undefined {
  if (value === undefined || value === '') return undefined;
  try {
    return toPlainDate(value);
  } catch {
    throw new BadRequestException(`${name} must be a date (YYYY-MM-DD)`);
  }
}

/**
 * Community-level figures (no member data), visible to admins and members
 * (security concept, access matrix).
 */
@ApiTags('analytics')
@Controller('analytics')
@Roles(Role.Admin, Role.Member)
export class AnalyticsController {
  constructor(private readonly aggregation: AggregationService) {}

  /** GET /api/v1/analytics/range: first and last day with data. */
  @Get('range')
  range(): Promise<DataRangeDto> {
    return this.aggregation.dataRange();
  }

  /** GET /api/v1/analytics/daily?from=&to=: daily balance; default the last 365 days. */
  @Get('daily')
  daily(@Query('from') from?: string, @Query('to') to?: string): Promise<DailyBalanceDto[]> {
    const [first, last] = this.range365(from, to);
    return this.aggregation.dailyBalances(first, last);
  }

  /** GET /api/v1/analytics/monthly?from=&to=: monthly key figures; default the last 365 days. */
  @Get('monthly')
  monthly(@Query('from') from?: string, @Query('to') to?: string): Promise<MonthlyFiguresDto[]> {
    const [first, last] = this.range365(from, to);
    return this.aggregation.monthly(first, last);
  }

  /** GET /api/v1/analytics/profile?day=: 15-minute profile of one day. */
  @Get('profile')
  profile(@Query('day') day?: string): Promise<ProfilePointDto[]> {
    const parsed = parseDay(day, 'day');
    if (!parsed) throw new BadRequestException('day is required (YYYY-MM-DD)');
    return this.aggregation.dayProfile(parsed);
  }

  private range365(from?: string, to?: string): [Temporal.PlainDate, Temporal.PlainDate] {
    const last = parseDay(to, 'to') ?? viennaToday(-1);
    const first = parseDay(from, 'from') ?? last.subtract({ days: 364 });
    if (Temporal.PlainDate.compare(first, last) > 0) {
      throw new BadRequestException('from must not be after to');
    }
    if (first.until(last).days >= MAX_DAYS) {
      throw new BadRequestException(`at most ${MAX_DAYS} days per request`);
    }
    return [first, last];
  }
}

import { BadRequestException, Controller, Get, Query } from '@nestjs/common';
import { ApiTags } from '@nestjs/swagger';
import type { TradingDayDto } from '@eg-aa/contracts';
import { Roles } from '../auth/auth.decorators.js';
import { Role } from '../auth/auth-user.js';
import { TradingReadService } from './trading-read.service.js';

/** Forecasts, positions and trade results: admins only (security concept, access matrix). */
@ApiTags('trading')
@Controller('trading')
@Roles(Role.Admin)
export class TradingReadController {
  constructor(private readonly trading: TradingReadService) {}

  /** GET /api/v1/trading/days?limit=30: the latest delivery days, newest first. */
  @Get('days')
  days(@Query('limit') limit?: string): Promise<TradingDayDto[]> {
    const parsed = limit === undefined ? 30 : Number(limit);
    if (!Number.isInteger(parsed) || parsed < 1 || parsed > 366) {
      throw new BadRequestException('limit must be an integer from 1 to 366');
    }
    return this.trading.days(parsed);
  }
}

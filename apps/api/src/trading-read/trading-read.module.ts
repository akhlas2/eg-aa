import { Module } from '@nestjs/common';
import { AggregationModule } from '../aggregation/aggregation.module.js';
import { TradingReadController } from './trading-read.controller.js';
import { TradingReadService } from './trading-read.service.js';

/** Read-only view of forecasts, positions and trades for the API process (D21: no partner client). */
@Module({
  imports: [AggregationModule],
  controllers: [TradingReadController],
  providers: [TradingReadService],
})
export class TradingReadModule {}

import { Module } from '@nestjs/common';
import { AggregationModule } from '../aggregation/aggregation.module.js';
import { ForecastModule } from '../forecast/forecast.module.js';
import { PositionService } from './position.service.js';

/** Forecast-position job: AIT client and position rules; no trading client (D21). */
@Module({
  imports: [ForecastModule, AggregationModule],
  providers: [PositionService],
  exports: [PositionService],
})
export class PositionModule {}

import { Module } from '@nestjs/common';
import { AggregationModule } from '../aggregation/aggregation.module.js';
import { CoreModule } from '../core.module.js';
import { ImportModule } from '../import/import.module.js';
import { PositionModule } from '../position/position.module.js';
import { TradingModule } from '../trading/trading.module.js';
import { JobRegistry } from './job-registry.js';

/** Root module for job runs: domain modules without the HTTP server. */
@Module({
  imports: [CoreModule, ImportModule, PositionModule, TradingModule, AggregationModule],
  providers: [JobRegistry],
})
export class JobsModule {}

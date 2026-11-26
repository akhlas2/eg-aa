import { Module } from '@nestjs/common';
import { AggregationService } from './aggregation.service.js';
import { AnalyticsController } from './analytics.controller.js';

@Module({
  controllers: [AnalyticsController],
  providers: [AggregationService],
  exports: [AggregationService],
})
export class AggregationModule {}

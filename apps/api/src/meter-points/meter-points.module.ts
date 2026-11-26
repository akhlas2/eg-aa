import { Module } from '@nestjs/common';
import { MeterPointsController } from './meter-points.controller.js';
import { MeterPointsService } from './meter-points.service.js';

@Module({
  controllers: [MeterPointsController],
  providers: [MeterPointsService],
  exports: [MeterPointsService],
})
export class MeterPointsModule {}

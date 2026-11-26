import { Module } from '@nestjs/common';
import { AggregationModule } from '../aggregation/aggregation.module.js';
import { ImportController } from './import.controller.js';
import { ImportService } from './import.service.js';
import { MeterPointSyncService } from './meter-point-sync.service.js';
import { OctoMeshClient } from './octomesh/octomesh.client.js';

@Module({
  imports: [AggregationModule],
  controllers: [ImportController],
  providers: [ImportService, MeterPointSyncService, OctoMeshClient],
  exports: [ImportService],
})
export class ImportModule {}

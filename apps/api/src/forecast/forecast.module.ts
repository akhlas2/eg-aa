import { Module } from '@nestjs/common';
import { AitClient } from './ait.client.js';

@Module({
  providers: [AitClient],
  exports: [AitClient],
})
export class ForecastModule {}

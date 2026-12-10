import { Module } from '@nestjs/common';
import { AitClient } from './ait.client.js';

/** AIT client; loaded by the forecast-position job only, never by the API process (D21). */
@Module({
  providers: [AitClient],
  exports: [AitClient],
})
export class ForecastModule {}

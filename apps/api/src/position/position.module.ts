import { Module } from '@nestjs/common';
import { ForecastModule } from '../forecast/forecast.module.js';
import { TradingModule } from '../trading/trading.module.js';
import { PositionService } from './position.service.js';

@Module({
  imports: [ForecastModule, TradingModule],
  providers: [PositionService],
  exports: [PositionService],
})
export class PositionModule {}

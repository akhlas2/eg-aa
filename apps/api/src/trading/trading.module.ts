import { Module } from '@nestjs/common';
import { ImcClient } from './imc.client.js';
import { TradingService } from './trading.service.js';

/** Trading job: IMC client and trading service; loaded by job processes only (D21). */
@Module({
  providers: [ImcClient, TradingService],
  exports: [TradingService],
})
export class TradingModule {}

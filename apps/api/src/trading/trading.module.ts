import { Module } from '@nestjs/common';
import { ImcClient } from './imc.client.js';

@Module({
  providers: [ImcClient],
  exports: [ImcClient],
})
export class TradingModule {}

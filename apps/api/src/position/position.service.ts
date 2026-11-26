import { Injectable, Logger } from '@nestjs/common';
import { notImplementedYet } from '../common/not-implemented.js';
import { AitClient } from '../forecast/ait.client.js';
import { ImcClient } from '../trading/imc.client.js';

/**
 * Day-ahead position for delivery day D: forecast from AIT (or fallback) → decidePosition()
 * → at most one position per day at the trading platform; frozen after market close.
 */
@Injectable()
export class PositionService {
  private readonly logger = new Logger(PositionService.name);

  constructor(
    private readonly ait: AitClient,
    private readonly imc: ImcClient,
  ) {}

  async prepare(deliveryDay: Temporal.PlainDate): Promise<void> {
    this.logger.log({ deliveryDay: deliveryDay.toString() }, 'position requested');
    // TODO(position): ait.requestForecast → decidePosition → imc.submitPosition, with audit entries.
    notImplementedYet('Day-ahead position', 'steps 5 and 6: forecast and trading');
  }

  async fetchResults(deliveryDay: Temporal.PlainDate): Promise<void> {
    this.logger.log({ deliveryDay: deliveryDay.toString() }, 'trade results requested');
    notImplementedYet('Trade results', 'step 6: trading');
  }
}

import { Injectable } from '@nestjs/common';
import type { components } from '@eg-aa/contracts/imc';
import { notImplementedYet } from '../common/not-implemented.js';

export type PositionRequest = components['schemas']['PositionRequest'];
export type Position = components['schemas']['Position'];
export type Trade = components['schemas']['Trade'];

/**
 * Client for an IMC trading platform (contract v0.3.1, 1.0 pending):
 * GET /markets?status=OPEN, POST /positions with an Idempotency-Key (UUID),
 * PUT/DELETE before closesAt, then GET allocations and trades.
 * Auth: `X-API-Key`. Every request sends an X-Request-Id for correlation.
 */
@Injectable()
export class ImcClient {
  submitPosition(_request: PositionRequest, _idempotencyKey: string): Promise<Position> {
    return Promise.resolve(notImplementedYet('IMC trading client', 'step 6: trading'));
  }

  tradesFor(_deliveryDate: string): Promise<Trade[]> {
    return Promise.resolve(notImplementedYet('IMC trade results', 'step 6: trading'));
  }
}

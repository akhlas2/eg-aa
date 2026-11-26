import { Injectable } from '@nestjs/common';
import type { components } from '@eg-aa/contracts/ait';
import { notImplementedYet } from '../common/not-implemented.js';

export type ForecastRequest = components['schemas']['ForecastRequest'];
export type Forecast = components['schemas']['Forecast'];

/**
 * Client for the AIT forecast services (REST contract v0.9, v1.0 from 27.11.2026):
 * POST /v1/forecasts (idempotent via requestId), then poll GET /v1/forecasts/{requestId}.
 * Auth: `Authorization: Bearer <api key>`, one key per community.
 */
@Injectable()
export class AitClient {
  requestForecast(_request: ForecastRequest): Promise<Forecast> {
    // TODO(forecast): typed fetch with timeout + retry; fallback forecast when AIT is down.
    return Promise.resolve(notImplementedYet('AIT forecast client', 'step 5: forecast'));
  }
}

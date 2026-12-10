import { Injectable, Logger } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import type { components } from '@eg-aa/contracts/ait';
import { z } from 'zod';
import { callPartner, PartnerError } from '../common/partner-http.js';
import type { Env } from '../config/env.js';

export type ForecastRequest = components['schemas']['ForecastRequest'];
export type ForecastResult = components['schemas']['ForecastResult'];

// Runtime check of the parts eg-aa relies on (threat P2, P11): a malformed answer is an error.
const finite = z.number().refine(Number.isFinite, 'must be a finite number');
const forecastSchema = z.object({
  requestId: z.string(),
  communityId: z.string(),
  deliveryDay: z.string(),
  status: z.enum(['PENDING', 'DONE', 'FAILED']),
  result: z
    .object({
      consumptionKwh: finite,
      productionKwh: finite,
      netKwh: finite,
      modelVersion: z.string(),
      dataUntil: z.string(),
    })
    .loose()
    .nullable(),
  error: z.object({ title: z.string() }).loose().nullable(),
});

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Client for the AIT forecast services (REST contract v1.0, 27.11.2026):
 * POST /v1/forecasts (idempotent via requestId), then poll GET /v1/forecasts/{requestId}.
 * Auth: `Authorization: Bearer <api key>`, one key per community. Only the forecast-position job
 * uses it (D21).
 */
@Injectable()
export class AitClient {
  private readonly logger = new Logger(AitClient.name);

  constructor(private readonly config: ConfigService<Env, true>) {}

  get configured(): boolean {
    return Boolean(
      this.config.get('AIT_BASE_URL', { infer: true }) &&
      this.config.get('AIT_API_KEY', { infer: true }),
    );
  }

  /** Requests the forecast for a delivery day and waits for it; throws PartnerError on failure. */
  async requestForecast(
    deliveryDay: Temporal.PlainDate,
    requestId: string,
  ): Promise<ForecastResult> {
    const base = this.config.get('AIT_BASE_URL', { infer: true });
    const key = this.config.get('AIT_API_KEY', { infer: true });
    if (!base || !key) throw new PartnerError('AIT is not configured (AIT_BASE_URL, AIT_API_KEY)');
    const timeoutMs = this.config.get('AIT_TIMEOUT_MS', { infer: true });
    const headers = { Authorization: `Bearer ${key}` };
    const request: ForecastRequest = {
      requestId,
      communityId: this.config.get('AIT_COMMUNITY_ID', { infer: true }),
      deliveryDay: deliveryDay.toString(),
    };

    const created = await callPartner({
      method: 'POST',
      url: new URL('/v1/forecasts', base).toString(),
      headers,
      body: request,
      timeoutMs,
      retries: 2,
    });
    this.logger.log(
      { deliveryDay: request.deliveryDay, requestId, status: created.status },
      'forecast requested',
    );

    const statusUrl = new URL(`/v1/forecasts/${requestId}`, base).toString();
    const deadline = Date.now() + this.config.get('AIT_MAX_WAIT_MS', { infer: true });
    for (;;) {
      const polled = await callPartner({
        method: 'GET',
        url: statusUrl,
        headers,
        timeoutMs,
        retries: 1,
      });
      const parsed = forecastSchema.safeParse(polled.body);
      if (!parsed.success)
        throw new PartnerError(
          `AIT answered a malformed forecast: ${parsed.error.issues[0]?.message ?? 'invalid'}`,
        );
      const forecast = parsed.data;
      if (forecast.requestId !== requestId || forecast.deliveryDay !== request.deliveryDay) {
        throw new PartnerError('AIT answered a forecast for another request');
      }
      if (forecast.status === 'DONE' && forecast.result) return forecast.result as ForecastResult;
      if (forecast.status === 'FAILED')
        throw new PartnerError(
          `AIT forecast failed: ${forecast.error?.title ?? 'no reason given'}`,
        );
      if (Date.now() >= deadline)
        throw new PartnerError(
          `AIT forecast still pending after ${this.config.get('AIT_MAX_WAIT_MS', { infer: true })} ms`,
        );
      await sleep(this.config.get('AIT_POLL_MS', { infer: true }));
    }
  }
}

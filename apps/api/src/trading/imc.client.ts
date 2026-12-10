import { Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import type { components } from '@eg-aa/contracts/imc';
import { callPartner, PartnerError, type PartnerRequest } from '../common/partner-http.js';
import type { Env } from '../config/env.js';

export type PositionRequest = components['schemas']['PositionRequest'];
export type Position = components['schemas']['Position'];
export type Market = components['schemas']['Market'];
export type Allocation = components['schemas']['Allocation'];
export type Trade = components['schemas']['Trade'];

/**
 * Client for the configured IMC trading platform (contract v0.3.1, shared by all three platforms):
 * GET /markets/{day}, POST /positions with an Idempotency-Key, PUT before close, then allocations
 * and trades. Auth: `X-API-Key`; every request sends an X-Request-Id. Only the trading job uses it (D21).
 */
@Injectable()
export class ImcClient {
  constructor(private readonly config: ConfigService<Env, true>) {}

  get platform(): string {
    return this.config.get('IMC_PLATFORM', { infer: true });
  }

  get configured(): boolean {
    return Boolean(
      this.config.get('IMC_BASE_URL', { infer: true }) &&
      this.config.get('IMC_API_KEY', { infer: true }),
    );
  }

  /** The market of a delivery day, or null if the platform has none (yet). */
  async market(deliveryDay: string): Promise<Market | null> {
    try {
      return (await this.call<Market>('GET', `/markets/${deliveryDay}`)).body;
    } catch (error) {
      if (error instanceof PartnerError && error.status === 404) return null;
      throw error;
    }
  }

  /** Submits a position; retries reuse the Idempotency-Key, so the platform creates it once (P4). */
  async submitPosition(request: PositionRequest, idempotencyKey: string): Promise<Position> {
    return (
      await this.call<Position>('POST', '/positions', request, {
        'Idempotency-Key': idempotencyKey,
      })
    ).body;
  }

  /** Our own position for a day at the platform, if any (after a lost answer). */
  async findPosition(deliveryDay: string): Promise<Position | undefined> {
    const list = (await this.call<Position[]>('GET', `/positions?deliveryDate=${deliveryDay}`))
      .body;
    return list.find((p) => p.status !== 'CANCELLED');
  }

  async position(id: string): Promise<Position> {
    return (await this.call<Position>('GET', `/positions/${encodeURIComponent(id)}`)).body;
  }

  /** Correction before market close; the contract only allows a new quantity. */
  async updatePosition(id: string, quantityKwh: number): Promise<Position> {
    return (
      await this.call<Position>('PUT', `/positions/${encodeURIComponent(id)}`, { quantityKwh })
    ).body;
  }

  async allocations(deliveryDay: string): Promise<Allocation[]> {
    return (await this.call<Allocation[]>('GET', `/markets/${deliveryDay}/allocations`)).body;
  }

  async trades(deliveryDay: string): Promise<Trade[]> {
    return (await this.call<Trade[]>('GET', `/markets/${deliveryDay}/trades`)).body;
  }

  private async call<T>(
    method: PartnerRequest['method'],
    path: string,
    body?: unknown,
    headers: Record<string, string> = {},
  ) {
    const base = this.config.get('IMC_BASE_URL', { infer: true });
    const key = this.config.get('IMC_API_KEY', { infer: true });
    if (!base || !key) throw new PartnerError('IMC is not configured (IMC_BASE_URL, IMC_API_KEY)');
    const response = await callPartner({
      method,
      url: new URL(path, base).toString(),
      headers: { 'X-API-Key': key, ...headers },
      body,
      timeoutMs: this.config.get('IMC_TIMEOUT_MS', { infer: true }),
      retries: this.config.get('IMC_RETRIES', { infer: true }),
      retryDelayMs: this.config.get('IMC_RETRY_DELAY_MS', { infer: true }),
    });
    return { ...response, body: response.body as T };
  }
}

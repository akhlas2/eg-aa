import { Injectable, Logger } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import type { Env } from '../../config/env.js';

export class OctoMeshError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = 'OctoMeshError';
  }
}

interface CachedToken {
  value: string;
  expiresAt: number;
}

const TOKEN_TIMEOUT_MS = 15_000;
const QUERY_TIMEOUT_MS = 60_000;
const MAX_ATTEMPTS = 3;

/**
 * GraphQL client for the OctoMesh tenant (client-credentials login, role StreamDataReader).
 * - Tokens are cached in memory and renewed shortly before they expire; never logged.
 * - Temporary failures (network, HTTP 429/5xx) are retried with backoff.
 * - GraphQL reports errors with HTTP 200 in the "errors" field; those are raised as errors.
 */
@Injectable()
export class OctoMeshClient {
  private readonly logger = new Logger(OctoMeshClient.name);
  private token?: CachedToken;

  constructor(private readonly config: ConfigService<Env, true>) {}

  get tenant(): string {
    return this.config.get('OCTO_TENANT', { infer: true });
  }

  async query<T>(query: string, variables?: Record<string, unknown>): Promise<T> {
    const url = `${this.config.get('OCTO_ASSETS_URL', { infer: true }).replace(/\/$/, '')}/tenants/${this.tenant}/GraphQL`;

    const response = await this.withRetry('GraphQL query', async () => {
      let res = await this.post(url, await this.authorizedJson({ query, variables }));
      if (res.status === 401) {
        // token revoked or expired early: fetch a new one once
        this.token = undefined;
        res = await this.post(url, await this.authorizedJson({ query, variables }));
      }
      return res;
    });

    const body = (await response.json()) as { data?: T; errors?: { message?: string }[] };
    if (body.errors?.length) {
      throw new OctoMeshError(
        `GraphQL: ${body.errors.map((e) => e.message ?? 'unknown error').join('; ')}`,
      );
    }
    if (!body.data) {
      throw new OctoMeshError('GraphQL response without data');
    }
    return body.data;
  }

  private async authorizedJson(payload: unknown): Promise<RequestInit> {
    return {
      method: 'POST',
      headers: {
        authorization: `Bearer ${await this.getToken()}`,
        'content-type': 'application/json',
      },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(QUERY_TIMEOUT_MS),
    };
  }

  private async getToken(): Promise<string> {
    if (this.token && Date.now() < this.token.expiresAt - 60_000) {
      return this.token.value;
    }
    const clientId = this.config.get('OCTO_CLIENT_ID', { infer: true });
    const clientSecret = this.config.get('OCTO_CLIENT_SECRET', { infer: true });
    if (!clientId || !clientSecret) {
      throw new OctoMeshError('OCTO_CLIENT_ID and OCTO_CLIENT_SECRET must be set');
    }

    const response = await this.withRetry('token request', () =>
      this.post(this.config.get('OCTO_TOKEN_URL', { infer: true }), {
        method: 'POST',
        headers: { 'content-type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
          grant_type: 'client_credentials',
          client_id: clientId,
          client_secret: clientSecret,
          scope: 'octo_api',
          acr_values: `tenant:${this.tenant}`,
        }),
        signal: AbortSignal.timeout(TOKEN_TIMEOUT_MS),
      }),
    );

    const body = (await response.json()) as { access_token?: string; expires_in?: number };
    if (!body.access_token) {
      throw new OctoMeshError('token response without access_token');
    }
    const lifetimeSeconds = body.expires_in ?? 300;
    this.token = { value: body.access_token, expiresAt: Date.now() + lifetimeSeconds * 1000 };
    this.logger.debug({ lifetimeSeconds }, 'new OctoMesh token');
    return body.access_token;
  }

  private async post(url: string, init: RequestInit): Promise<Response> {
    return fetch(url, init);
  }

  /** Retries network errors and HTTP 429/5xx; other non-2xx answers fail immediately. */
  private async withRetry(what: string, attempt: () => Promise<Response>): Promise<Response> {
    let lastError: unknown;
    for (let i = 1; i <= MAX_ATTEMPTS; i++) {
      try {
        const response = await attempt();
        if (response.ok) {
          return response;
        }
        const retryable = response.status === 429 || response.status >= 500;
        const error = new OctoMeshError(
          `${what} failed: HTTP ${response.status}${await oauthErrorCode(response)}`,
          response.status,
        );
        if (!retryable) {
          throw error;
        }
        lastError = error;
      } catch (error) {
        if (
          error instanceof OctoMeshError &&
          error.status &&
          error.status < 500 &&
          error.status !== 429
        ) {
          throw error;
        }
        lastError = error;
      }
      if (i < MAX_ATTEMPTS) {
        const delayMs = 500 * 2 ** (i - 1);
        this.logger.warn({ what, attempt: i, delayMs }, 'OctoMesh call failed, retrying');
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      }
    }
    throw lastError instanceof Error ? lastError : new OctoMeshError(`${what} failed`);
  }
}

/** Adds the OAuth error code (e.g. "invalid_client") if present; never the full body. */
async function oauthErrorCode(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { error?: unknown };
    return typeof body.error === 'string' ? ` (${body.error})` : '';
  } catch {
    return '';
  }
}

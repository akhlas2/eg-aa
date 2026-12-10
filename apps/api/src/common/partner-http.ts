import { randomUUID } from 'node:crypto';

/** A partner call that failed: HTTP status and contract error code if the partner answered. */
export class PartnerError extends Error {
  readonly status: number | undefined;
  readonly code: string | undefined;

  constructor(message: string, status?: number, code?: string) {
    super(message);
    this.name = 'PartnerError';
    this.status = status;
    this.code = code;
  }

  /** network errors, timeouts, 429 and 5xx may succeed on a later attempt */
  get retryable(): boolean {
    return this.status === undefined || this.status === 429 || this.status >= 500;
  }
}

export interface PartnerRequest {
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  url: string;
  headers: Record<string, string>;
  body?: unknown;
  timeoutMs: number;
  /** extra attempts for retryable failures; every attempt sends the same headers */
  retries?: number;
  retryDelayMs?: number;
}

export interface PartnerResponse {
  status: number;
  body: unknown;
  requestId: string;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * JSON call to a partner service with timeout and retries (threats P9, P10). The same
 * `X-Request-Id` is used for all attempts, so the partner's logs show one logical request.
 * Credentials travel only in the headers the caller passes and never appear in errors.
 */
export async function callPartner(request: PartnerRequest): Promise<PartnerResponse> {
  const requestId = randomUUID();
  const attempts = 1 + (request.retries ?? 0);
  let lastError: PartnerError | undefined;
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      const response = await fetch(request.url, {
        method: request.method,
        headers: {
          Accept: 'application/json',
          'X-Request-Id': requestId,
          ...(request.body === undefined ? {} : { 'Content-Type': 'application/json' }),
          ...request.headers,
        },
        body: request.body === undefined ? undefined : JSON.stringify(request.body),
        signal: AbortSignal.timeout(request.timeoutMs),
      });
      const text = await response.text();
      let body: unknown = null;
      if (text) {
        try {
          body = JSON.parse(text);
        } catch {
          body = text.slice(0, 200);
        }
      }
      if (response.ok) return { status: response.status, body, requestId };
      const details = (body ?? {}) as {
        code?: string;
        message?: string;
        title?: string;
        detail?: string;
      };
      lastError = new PartnerError(
        `${request.method} ${new URL(request.url).pathname} answered ${response.status}: ${details.message ?? details.detail ?? details.title ?? 'no details'}`,
        response.status,
        details.code,
      );
    } catch (error) {
      const reason =
        error instanceof Error && error.name === 'TimeoutError'
          ? `timed out after ${request.timeoutMs} ms`
          : 'not reachable';
      lastError = new PartnerError(`${request.method} ${new URL(request.url).pathname} ${reason}`);
    }
    if (!lastError.retryable || attempt === attempts) break;
    await sleep((request.retryDelayMs ?? 500) * 2 ** (attempt - 1));
  }
  throw lastError ?? new PartnerError('no attempt made');
}

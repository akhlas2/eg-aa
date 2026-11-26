import type { ConfigService } from '@nestjs/config';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Env } from '../../config/env.js';
import { OctoMeshClient, OctoMeshError } from './octomesh.client.js';

const settings: Partial<Env> = {
  OCTO_TENANT: 'eg-test',
  OCTO_TOKEN_URL: 'https://connect.example/connect/token',
  OCTO_ASSETS_URL: 'https://assets.example',
  OCTO_CLIENT_ID: 'client-id',
  OCTO_CLIENT_SECRET: 'super-secret-value',
};
const config = { get: (key: keyof Env) => settings[key] } as unknown as ConfigService<Env, true>;

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const token = () => json(200, { access_token: 'token-1', expires_in: 3600 });

function mockFetch(...responses: Response[]) {
  const fetchMock = vi.fn<typeof fetch>();
  for (const response of responses) fetchMock.mockResolvedValueOnce(response);
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('OctoMeshClient', () => {
  it('logs in once and reuses the token', async () => {
    const fetchMock = mockFetch(
      token(),
      json(200, { data: { a: 1 } }),
      json(200, { data: { a: 2 } }),
    );
    const client = new OctoMeshClient(config);

    await expect(client.query('{ a }')).resolves.toEqual({ a: 1 });
    await expect(client.query('{ a }')).resolves.toEqual({ a: 2 });

    const urls = fetchMock.mock.calls.map(([url]) => String(url));
    expect(urls.filter((u) => u.includes('/connect/token'))).toHaveLength(1);
    expect(urls[1]).toBe('https://assets.example/tenants/eg-test/GraphQL');
    const body = String(fetchMock.mock.calls[0]![1]!.body);
    expect(body).toContain('acr_values=tenant%3Aeg-test');
  });

  it('raises GraphQL errors that arrive with HTTP 200', async () => {
    mockFetch(token(), json(200, { errors: [{ message: 'Invalid column paths: timestamp' }] }));
    await expect(new OctoMeshClient(config).query('{ a }')).rejects.toThrow(
      'GraphQL: Invalid column paths: timestamp',
    );
  });

  it('retries a temporary outage', async () => {
    mockFetch(token(), json(503, {}), json(200, { data: { ok: true } }));
    await expect(new OctoMeshClient(config).query('{ ok }')).resolves.toEqual({ ok: true });
  });

  it('fails immediately on rejected credentials, without leaking them', async () => {
    const fetchMock = mockFetch(json(400, { error: 'invalid_client' }));
    const error = await new OctoMeshClient(config).query('{ a }').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(OctoMeshError);
    expect((error as Error).message).toBe('token request failed: HTTP 400 (invalid_client)');
    expect((error as Error).message).not.toContain('super-secret-value');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

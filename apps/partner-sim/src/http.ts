import { randomUUID } from 'node:crypto';
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';

/** Error with an HTTP status and a contract error code; turned into the error body of the role. */
export class HttpError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export interface Reply {
  status: number;
  body?: unknown;
  headers?: Record<string, string>;
  contentType?: string;
}

export interface Ctx {
  method: string;
  url: URL;
  params: Record<string, string>;
  headers: IncomingMessage['headers'];
  requestId: string;
  body: unknown;
}

type Handler = (ctx: Ctx) => Reply | Promise<Reply>;

interface Route {
  method: string;
  pattern: RegExp;
  keys: string[];
  handler: Handler;
}

/** `route('GET', '/markets/:date', handler)` */
export function route(method: string, path: string, handler: Handler): Route {
  const keys: string[] = [];
  const source = path.replace(/:(\w+)/g, (_, key: string) => {
    keys.push(key);
    return '([^/]+)';
  });
  return { method, pattern: new RegExp(`^${source}$`), keys, handler };
}

const MAX_BODY = 64 * 1024;

async function readJson(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req) {
    size += (chunk as Buffer).length;
    if (size > MAX_BODY) throw new HttpError(413, 'VALIDATION_FAILED', 'request body too large');
    chunks.push(chunk as Buffer);
  }
  if (size === 0) return undefined;
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    throw new HttpError(400, 'VALIDATION_FAILED', 'body is not valid JSON');
  }
}

export interface ServerOptions {
  name: string;
  routes: Route[];
  /** runs before routing, e.g. fault injection; a reply ends the request */
  before?: (ctx: Ctx) => Reply | undefined | Promise<Reply | undefined>;
  errorBody: (error: HttpError, ctx: Ctx) => Reply;
}

export function createJsonServer(options: ServerOptions): Server {
  return createServer((req, res) => void handle(options, req, res));
}

async function handle(options: ServerOptions, req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? '/', 'http://localhost');
  const header = req.headers['x-request-id'];
  const ctx: Ctx = {
    method: req.method ?? 'GET',
    url,
    params: {},
    headers: req.headers,
    requestId: typeof header === 'string' && header.length <= 100 ? header : randomUUID(),
    body: undefined,
  };
  let reply: Reply;
  try {
    ctx.body = await readJson(req);
    reply = (await options.before?.(ctx)) ?? (await dispatch(options.routes, ctx));
  } catch (error) {
    const httpError =
      error instanceof HttpError ? error : new HttpError(500, 'INTERNAL_ERROR', 'internal error');
    if (!(error instanceof HttpError)) console.error(`[${options.name}]`, error);
    reply = options.errorBody(httpError, ctx);
  }
  const body = reply.body === undefined ? '' : JSON.stringify(reply.body);
  res.writeHead(reply.status, {
    ...(body ? { 'Content-Type': reply.contentType ?? 'application/json; charset=utf-8' } : {}),
    'X-Request-Id': ctx.requestId,
    ...reply.headers,
  });
  res.end(body);
  if (process.env.SIM_LOG !== 'off') {
    console.log(`[${options.name}] ${ctx.method} ${url.pathname}${url.search} -> ${reply.status}`);
  }
}

function dispatch(routes: Route[], ctx: Ctx): Reply | Promise<Reply> {
  let pathMatched = false;
  for (const r of routes) {
    const match = r.pattern.exec(ctx.url.pathname);
    if (!match) continue;
    pathMatched = true;
    if (r.method !== ctx.method) continue;
    ctx.params = Object.fromEntries(
      r.keys.map((key, i) => [key, decodeURIComponent(match[i + 1] ?? '')]),
    );
    return r.handler(ctx);
  }
  throw pathMatched
    ? new HttpError(405, 'VALIDATION_FAILED', `method ${ctx.method} not allowed`)
    : new HttpError(404, 'NOT_FOUND', `no route ${ctx.url.pathname}`);
}

export function listen(server: Server, port: number, host: string): Promise<number> {
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, host, () => {
      const address = server.address();
      resolve(typeof address === 'object' && address ? address.port : port);
    });
  });
}

export const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export const DATE = /^\d{4}-\d{2}-\d{2}$/;
export const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isValidDate(value: unknown): value is string {
  if (typeof value !== 'string' || !DATE.test(value)) return false;
  try {
    Temporal.PlainDate.from(value);
    return true;
  } catch {
    return false;
  }
}

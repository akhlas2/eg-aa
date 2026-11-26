import { randomUUID } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import type { Params } from 'nestjs-pino';
import type { Env } from './env.js';

const REQUEST_ID_PATTERN = /^[\w.-]{1,128}$/;

/**
 * Structured JSON logs to stdout (collected by Kubernetes and dash0).
 * Every request gets an ID: taken from X-Request-Id if valid, otherwise generated,
 * and returned in the response header so callers can correlate.
 */
export function loggerOptions(env: Pick<Env, 'LOG_LEVEL' | 'LOG_FORMAT'>): Params {
  return {
    pinoHttp: {
      level: env.LOG_LEVEL,
      transport:
        env.LOG_FORMAT === 'pretty'
          ? { target: 'pino-pretty', options: { singleLine: true } }
          : undefined,
      genReqId: (req: IncomingMessage, res: ServerResponse) => {
        const incoming = req.headers['x-request-id'];
        const id =
          typeof incoming === 'string' && REQUEST_ID_PATTERN.test(incoming)
            ? incoming
            : randomUUID();
        res.setHeader('X-Request-Id', id);
        return id;
      },
      // Credentials never end up in logs.
      redact: [
        'req.headers.authorization',
        'req.headers.cookie',
        'req.headers["x-api-key"]',
        'res.headers["set-cookie"]',
      ],
      autoLogging: {
        ignore: (req: IncomingMessage) => req.url === '/health' || req.url === '/ready',
      },
    },
  };
}

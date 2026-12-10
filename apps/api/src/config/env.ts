import { z } from 'zod';

const optionalUrl = z.url().optional();

export const envSchema = z
  .object({
    NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
    PORT: z.coerce.number().int().positive().default(3000),
    DATABASE_URL: z.url(),
    LOG_LEVEL: z.enum(['fatal', 'error', 'warn', 'info', 'debug', 'trace']).default('info'),
    LOG_FORMAT: z.enum(['json', 'pretty']).default('json'),
    // Secure default: without explicit configuration every API call needs a real login.
    AUTH_MODE: z.enum(['dev', 'oidc']).default('oidc'),
    SWAGGER_ENABLED: z.stringbool().default(false),
    PUBLIC_DIR: z.string().optional(),

    OCTO_TENANT: z.string().default('eg-aa'),
    OCTO_TOKEN_URL: z.url().default('https://connect.machasing.com/connect/token'),
    OCTO_ASSETS_URL: z.url().default('https://assets.machasing.com'),
    OCTO_CLIENT_ID: z.string().optional(),
    OCTO_CLIENT_SECRET: z.string().optional(),

    // AIT forecast (contract v1.0); only the forecast-position job needs the key (D21)
    AIT_BASE_URL: optionalUrl,
    AIT_API_KEY: z.string().optional(),
    AIT_COMMUNITY_ID: z.string().default('eg-aa'),
    AIT_TIMEOUT_MS: z.coerce.number().int().positive().default(10_000),
    AIT_POLL_MS: z.coerce.number().int().positive().default(1_000),
    AIT_MAX_WAIT_MS: z.coerce.number().int().positive().default(60_000),

    // IMC trading platform (contract v0.3.1): one configured platform per delivery day (D22);
    // only the trading job needs the key (D21)
    IMC_PLATFORM: z.string().default('A'),
    IMC_BASE_URL: optionalUrl,
    IMC_API_KEY: z.string().optional(),
    IMC_TIMEOUT_MS: z.coerce.number().int().positive().default(10_000),
    IMC_RETRIES: z.coerce.number().int().min(0).max(10).default(3),
    IMC_RETRY_DELAY_MS: z.coerce.number().int().min(0).default(500),
  })
  .refine((env) => !(env.AUTH_MODE === 'dev' && env.NODE_ENV === 'production'), {
    message: 'AUTH_MODE=dev is not allowed when NODE_ENV=production',
    path: ['AUTH_MODE'],
  });

export type Env = z.infer<typeof envSchema>;

/** Validates the environment at startup; the app refuses to start with invalid configuration. */
export function validateEnv(raw: Record<string, unknown>): Env {
  // Kubernetes ConfigMaps often contain empty strings for "not set".
  const cleaned = Object.fromEntries(Object.entries(raw).filter(([, value]) => value !== ''));
  const result = envSchema.safeParse(cleaned);
  if (!result.success) {
    throw new Error(`Invalid configuration:\n${z.prettifyError(result.error)}`);
  }
  return result.data;
}

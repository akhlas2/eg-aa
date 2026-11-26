import { defineConfig } from 'prisma/config';

// Prisma 7 no longer reads .env files itself. Load one if it exists (local development);
// in CI, Docker and Kubernetes the variables come from the environment.
try {
  process.loadEnvFile('.env');
} catch {
  // no .env file
}

export default defineConfig({
  schema: 'prisma/schema.prisma',
  migrations: { path: 'prisma/migrations' },
  datasource: {
    // `prisma generate` needs no database; `migrate` and `studio` need a real URL.
    url: process.env.DATABASE_URL ?? 'postgresql://unset:unset@localhost:5432/unset',
  },
});

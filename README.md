# eg-aa

Energy community **eg-aa**: semester project in _Verteilte Systeme und Cloud-Technologien_,
FH Salzburg, WS 2026/27.

The community imports its meter data from OctoMesh, checks data quality, gets a forecast for the next
delivery day from an AIT forecast service, and submits one offer or demand per day to an IMC trading
platform. Architecture, decisions and interfaces: [docs/architecture.pdf](docs/architecture.pdf).

## Structure

| Path                               | Content                                                     |
| ---------------------------------- | ----------------------------------------------------------- |
| `apps/api`                         | NestJS backend: REST API, dashboard host, scheduled jobs    |
| `apps/api/src/<module>`            | One module per component of the architecture diagram        |
| `apps/api/prisma`                  | Database schema and migrations (PostgreSQL)                 |
| `apps/web`                         | React dashboard, built with Vite                            |
| `packages/contracts`               | Shared types; generated from the AIT and IMC OpenAPI specs  |
| `deploy`                           | Docker Compose (local) and Kubernetes manifests (kind, lab) |
| `docs`                             | Architecture document (LaTeX)                               |
| `Dockerfile`, `.github/workflows/` | One image for app, jobs and migrations; CI                  |

| Component (diagram)    | Backend module       | Status                                      |
| ---------------------- | -------------------- | ------------------------------------------- |
| EG REST API, login     | `auth`, `health`     | guard, roles, audit; OIDC login to do       |
| Meter-point management | `meter-points`       | list endpoint; create/edit/deactivate to do |
| Import and validation  | `import`             | quality checks ported; importer to do       |
| Aggregation            | `aggregation`        | to do                                       |
| Day-ahead position     | `position`           | decision rule done; workflow to do          |
| Forecast client (AIT)  | `forecast`           | typed stub                                  |
| Trading client (IMC)   | `trading`            | typed stub                                  |
| Scheduled jobs         | `jobs`, `src/job.ts` | runner done; CronJobs suspended             |
| Audit log              | `audit`              | done                                        |

## Getting started

Needs Node 26, pnpm 11 and Docker.

```sh
pnpm install
pnpm dev                                 # PostgreSQL + migrations, then API :3000 and dashboard :5173
```

`pnpm dev` creates `apps/api/.env` from `.env.example` if it is missing (local settings,
git-ignored, never overwritten), starts PostgreSQL in Docker and waits until it is ready
(`pnpm db:up`), applies the migrations (`pnpm db:migrate`) and then runs the API and the dashboard
in watch mode (`pnpm dev:apps`). Stop it with Ctrl+C; the database keeps running until
`pnpm db:down`. The import jobs also need the OctoMesh client ID and secret in `apps/api/.env`.

| URL                                  | What                                        |
| ------------------------------------ | ------------------------------------------- |
| http://localhost:5173                | Dashboard (Vite dev server, proxies `/api`) |
| http://localhost:3000/api/v1/...     | REST API                                    |
| http://localhost:3000/api/docs       | API documentation (Swagger)                 |
| http://localhost:3000/health, /ready | Liveness and readiness                      |

Everything in containers, with the same restrictions as on the cluster (non-root, read-only filesystem):

```sh
docker compose -f deploy/compose.yaml --profile app up --build   # then http://localhost:3000
docker compose -f deploy/compose.yaml --profile app down          # stop
```

## Scripts

| Command                                         | What it does                                                       |
| ----------------------------------------------- | ------------------------------------------------------------------ |
| `pnpm dev`                                      | Database, migrations, then API and dashboard in watch mode         |
| `pnpm lint`, `pnpm format`                      | ESLint, Prettier                                                   |
| `pnpm typecheck`, `pnpm test`, `pnpm build`     | Same checks as CI                                                  |
| `pnpm build:api`, `pnpm build:web`              | Build one app                                                      |
| `pnpm db:up`, `pnpm db:down`, `pnpm db:migrate` | Start or stop PostgreSQL, apply migrations                         |
| `pnpm data:check`                               | Test the OctoMesh login (expects 16 metering points, 36 registers) |
| `pnpm data:history`                             | Import the whole history from 10.11.2024 (a few minutes)           |
| `pnpm data:import [YYYY-MM-DD]`                 | Import one day (default: yesterday; complete after 20:00 UTC)      |
| `pnpm data:backfill <from> [to]`                | Import a range of days (default end: yesterday)                    |
| `pnpm data:aggregate <from> [to]`               | Recompute the daily totals from the stored readings                |
| `pnpm trading:forecast [YYYY-MM-DD]`            | Forecast and position for a delivery day (default: tomorrow)       |
| `pnpm trading:run [YYYY-MM-DD]`                 | Submit, correct or settle positions (default: every open one)      |
| `pnpm sim`, `pnpm sim:ctl <command>`            | Local AIT and trading platforms, see `apps/partner-sim/README.md`  |
| `pnpm sim:fixture`                              | Export daily totals for the AIT stand-in (needs the database)      |
| `pnpm job <name> [args]`                        | Run any other job, e.g. `sync-meter-points`                        |
| `pnpm contracts:generate`                       | Regenerate AIT/IMC types from `packages/contracts/specs`           |
| `pnpm --filter @eg-aa/api prisma:migrate:dev`   | Create a migration after changing `schema.prisma`                  |

The `data:*` and `job` commands prepare the database and build the API first (about 10 s), so they
work on a fresh clone. They need the OctoMesh client ID and secret in `apps/api/.env`.
All jobs: `src/jobs/job-registry.ts` in `apps/api`.

## Configuration and secrets

All settings are environment variables, validated at startup (`apps/api/src/config/env.ts`); the
template is `apps/api/.env.example`. Secrets never go into Git: locally they live in `.env`, on the
cluster in Kubernetes Secrets (see [deploy/README.md](deploy/README.md)). Credentials are shared only
through a safe channel, never in chats, tickets or AI conversations.

`AUTH_MODE=dev` makes every request a fixed admin user for local development; the app refuses to
start with it when `NODE_ENV=production`. The default `AUTH_MODE=oidc` rejects all API calls until
the login via OctoMesh is implemented.

## Next steps

1. Importer: metering points and 15-minute readings from OctoMesh into PostgreSQL
2. Aggregation: daily and 15-minute totals, key figures, actual net energy
3. Dashboard: data quality and energy profiles with charts
4. Login via OctoMesh (OpenID Connect), roles for admins and members
5. Forecast client (AIT REST contract v1.0) with fallback
6. Trading client (IMC contract) and trade results
7. OpenTelemetry to dash0; smaller image

## Python prototype

The first version of eg-aa (Python/FastAPI) is kept in [`python-prototype/`](python-prototype/)
with its full history, so both versions can be compared. It is not part of the pnpm workspace,
the lint and format checks or the Docker image; see its own README to run it.

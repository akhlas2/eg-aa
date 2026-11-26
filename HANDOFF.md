# Handoff: eg-aa v2

State: evening of 26 November 2026, before Labor 4a (27.11.2026). Read this first when you pick
the project up again; it says what exists, what is verified, what is open and which rules apply.

## The project

eg-aa is our energy community (Energiegemeinschaft) in the course "Verteilte Systeme und
Cloud-Technologien", FH Salzburg, WS 2026/27. The lecturers run a simulated community on
OctoMesh (tenant `eg-aa`, preset GEWERBEPARK: 8 businesses, 4 households, 4 PV systems of
100 kWp). We build the community's own system: import and check the metering data, derive the
daily balance, later forecast (AIT), trade on a test market (IMC) and bill the members.

The authoritative course material is the course repository
<https://github.com/fhgerald/vsct-lab-studierende> (page 8 is the page for community teams).
This repository (`eg-aa-v2`) is a restructure of the first prototype (Python/FastAPI); the
reusable parts were ported (see `docs/architecture.pdf`, decision D1). The restructure is still to
be agreed in the team.

## Where things are

| Path                       | What                                                                                                                     |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `apps/api`                 | NestJS 12 backend (ESM), Prisma 7 + PostgreSQL 18, scheduled jobs (`src/job.ts`, `src/jobs/job-registry.ts`)             |
| `apps/api/src/import`      | OctoMesh client (OAuth2 client credentials, GraphQL), importer with checks and revisions                                 |
| `apps/api/src/aggregation` | Daily balance: `daily_total` table, `/api/v1/analytics/*` (range, daily, monthly, profile)                               |
| `apps/web`                 | React 19 + Vite dashboard (Recharts): Overview, Daily balance, Energy profiles, Data quality, Meter points               |
| `packages/contracts`       | Shared API types; generated types of the AIT and IMC OpenAPI contracts                                                   |
| `deploy`                   | `compose.yaml` (local), Kustomize base + overlays `kind` and `cloud-lab`                                                 |
| `docs`                     | LaTeX: `architecture` (compliance matrix, diagrams), `security-concept`, `community-report` (Lab 4a); PDFs are committed |
| `.github`                  | CI (lint, tests, build, image, Trivy) and Dependabot; runs only on GitHub                                                |

## Run locally

Needs Node 26, pnpm 11 and Docker. Copy `apps/api/.env.example` to `apps/api/.env` and add the
OctoMesh client ID and secret (from the course, through a safe channel; never commit them).

```sh
pnpm install
pnpm db:up && pnpm db:migrate                        # PostgreSQL in Docker (pnpm dev does this too)
pnpm --filter @eg-aa/api build
pnpm --filter @eg-aa/api job octomesh-check          # login works? 16 points, 36 registers
pnpm --filter @eg-aa/api job backfill-readings 2024-11-10   # whole history, a few minutes
pnpm --filter @eg-aa/api job import-readings         # one day (default: yesterday)
pnpm --filter @eg-aa/api job aggregate-days 2024-11-10 2026-11-25  # rebuild daily totals if needed
pnpm dev                                             # database + migrations, API :3000, dashboard :5173
```

Day to day, `pnpm dev` alone is enough once `.env` exists and the history is imported.

Checks: `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test` (62 tests),
`pnpm build`. Documents: `cd docs && latexmk -pdf <name>.tex && latexmk -c`; refresh the report
data first with `bash docs/data/export.sh` (needs the postgres container).

The local database holds the whole history 10.11.2024 to 25.11.2026 (746 days, 2.58 million
values). It is a snapshot: it only grows when `import-readings` runs (after 21:00 Vienna time).

## Status against the course

Details and sources: compliance matrix in `docs/architecture.pdf`.

- **Labor 4a (27.11.)**, all four goals covered: simulated community (report section 2), data
  analysis and visualisation (report section 3 and dashboard), OctoMesh GraphQL interface
  (report section 4), application diagram (`architecture.pdf`). Daily balance from the
  distribution D+1 is implemented.
- **Overdue from earlier milestones:**
  - first deployment through the Infra team's CI/CD template, plus dash0 (needs a kubeconfig;
    the team decided to stay local until things are tested)
  - own master data via the course's import script (`scripts/import-stammdaten.py` in the course
    repository; needs octo-cli and a personal login)
  - AIT data product (daily totals for the forecast): clarify whether it is still required
  - security concept (`docs/security-concept.pdf`) to the Security Board for review
- **Next labs:** Labor 4b (~04.12.) own meters via the adapter routes with the role
  `MeterReporter`; M3 (~11.12.) login via OctoMesh (OIDC), member billing (L1/L2 only), forecast
  client, position and trading client.

## What is verified

- Import against the real OctoMesh: complete except the first day (10.11.2024: the simulation
  starts at 01:00 Vienna time and has no distribution that day). Re-import changes nothing.
- Distribution rule Σ G.03 = Σ (G.01T − P.01T) holds on every day (difference < 0.001 kWh).
- Raw readings, API and report agree (checked for 21.06.2026; offer and demand days 194 / 551;
  D 64.6 %, U 20.6 %, both inside the preset's ranges D 55–75 %, U 12–35 %).
- **Not verified yet:** comparison with sums OctoMesh computes itself (next step 1).

## Next steps

1. **Cross-check against OctoMesh's own sums.** The rollup archives `ec0000000000000000000a02`
   to `a06` hold sums per hour, day, week, month and year. Plan: one test request to confirm the
   archive IDs, column names and whether day boundaries are UTC or Vienna time; then the monthly
   sums (about 900 rows, one request) per register against our data, summed locally with the same
   boundaries; daily sums (about 27 requests) only for months that differ. Small compared with
   the history import (about 2,600 requests).
2. **Repository setup, to be decided in the team.** Plan: primary copy on a self-hosted git server,
   plus the team's GitHub repository. This repository has its own history (no common commit with
   the prototype), so push to a new branch there instead of overwriting `main`, and choose one
   copy as the source of truth. The cluster cannot reach a home network, and the course example
   builds images to `ghcr.io`; ask the Infra team what their template needs.
3. Overdue items above, then Labor 4b.
4. Optional: own simulated metering points (course page 4, "Eigene simulierte Zählpunkte"; values
   appear the morning after the day they are set up).

## Rules

- Credentials never go into the repository, a chat, a ticket or an AI conversation, and are not
  shared within the group (course rule). `.env`, kubeconfigs and `deploy/k8s/*.env` are
  git-ignored; check `git status` before every commit.
- No push and no deployment to the shared cluster without an explicit decision of the team.
- Destructive database commands (`prisma migrate reset` and similar) only with explicit consent
  each time.
- OctoMesh's lab platform is shared: keep requests small (one token per run, paging with 1,000
  rows, backoff is built into the client).

## Domain facts and OctoMesh pitfalls

- Registers: `1-1:1.9.0 G.01` consumption, `1-1:2.9.0 G.01` production, `G.03` consumption
  covered by the community, `G.01T` production fed into the community (production ×
  participation factor), `P.01T` surplus. Only L1 and L2 values are billable.
- Daily balance (course): surplus = Σ P.01T, shortfall = Σ (consumption − G.03),
  net = surplus − shortfall; net > 0 offer, net < 0 demand. Because of the distribution rule,
  net = Σ G.01T − Σ consumption (≈ production − consumption while all producers take part with
  100 %, as in eg-aa now). Days without distribution values get no balance (`distributed: false`).
- Days are Vienna days: 96 quarter-hours, 92 and 100 on the days of the time change.
- Timing: the simulation runs at 04:30 UTC and computes the previous day; the distribution runs
  at 20:00 UTC and writes G.03, G.01T, P.01T of the previous day. The data is not live.
- The simulation is deterministic for now (noise off, clear sky): consumption is 1,438.4 kWh on
  every complete day, production repeats yearly. The course announces weather and noise later.
- OctoMesh: the token request needs `scope=octo_api` and `acr_values=tenant:eg-aa`; GraphQL
  errors arrive with HTTP 200 in `errors`; the row field `timestamp` is the END of the
  quarter-hour (use `window_start`); sort by `window_start` and `rtId` (`timestamp` is not a
  sortable column).

## Notes for coding agents

- The development machine runs Windows (PowerShell and Git Bash). Shell heredocs and `sed`
  mangle backslashes: edit LaTeX and other backslash-heavy files with a file-edit tool.
- Prisma 7 uses the `prisma-client` generator (output `apps/api/src/generated/prisma`,
  git-ignored, created by `prisma generate`) and `prisma.config.ts`.
- TypeScript stays on 6.0 until the Nest CLI and typescript-eslint support 7.
- Chart colours are tokens in `apps/web/src/styles.css` (light and dark, checked for colour-vision
  deficiencies): consumption and demand blue, production and offer orange, covered aqua.

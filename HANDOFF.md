# Handoff: eg-aa v2

State: 10 December 2026, prepared for the lab of 11 December: application design v1.0
(`docs/architecture.pdf`, decisions D1 to D22), security concept v2 with data-flow diagrams and 64
threats (`docs/security-concept.pdf`), and the local simulation of forecast and trading platforms
(`apps/partner-sim`, forecast-position and trading jobs, dashboard page). Since 10 December there is
one branch, `main` (section "Branches and remotes"). Read this first
when you pick the project up again; it says what exists, what is verified, what is open and which
rules apply.

## The project

eg-aa is our energy community (Energiegemeinschaft) in the course "Verteilte Systeme und
Cloud-Technologien", FH Salzburg, WS 2026/27. The lecturers run a simulated community on
OctoMesh (tenant `eg-aa`, preset GEWERBEPARK: 8 businesses, 4 households, 4 PV systems of
100 kWp). We build the community's own system: import and check the metering data, derive the
daily balance, later forecast (AIT), trade on a test market (IMC) and bill the members.

The authoritative course material is the course repository
<https://github.com/fhgerald/vsct-lab-studierende> (page 8 is the page for community teams).
This repository (`eg-aa-v2`) is a restructure of the first prototype (Python/FastAPI); the
reusable parts were ported (see `docs/architecture.pdf`, decision D1). The team agreed on 10.12.:
the team's GitHub repository keeps the Python prototype on its `main`, the user's branch there
holds eg-aa v2, and eg-aa v2 is what gets deployed.

## Where things are

| Path                       | What                                                                                                                     |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `apps/api`                 | NestJS 12 backend (ESM), Prisma 7 + PostgreSQL 18, scheduled jobs (`src/job.ts`, `src/jobs/job-registry.ts`)             |
| `apps/api/src/import`      | OctoMesh client (OAuth2 client credentials, GraphQL), importer with checks and revisions                                 |
| `apps/api/src/aggregation` | Daily balance: `daily_total` table, `/api/v1/analytics/*` (range, daily, monthly, profile)                               |
| `apps/api/src/position`    | Forecast-position job: AIT forecast or marked fallback, plausibility check, one position per day (D16)                   |
| `apps/api/src/trading`     | Trading job: IMC client, submit with Idempotency-Key, correct before close, store allocation and trades (D21, D22)       |
| `apps/web`                 | React 19 + Vite dashboard (Recharts): Overview, Daily balance, Energy profiles, Data quality, Meter points, Trading      |
| `apps/partner-sim`         | Local AIT stand-in and three IMC platforms (D22), no runtime dependencies; `README.md` has the demo                      |
| `packages/contracts`       | Shared API types; generated types of the AIT and IMC OpenAPI contracts                                                   |
| `deploy`                   | `compose.yaml` (local), Kustomize base + overlays `kind` and `cloud-lab`                                                 |
| `docs`                     | LaTeX: `architecture` (compliance matrix, diagrams), `security-concept`, `community-report` (Lab 4a); PDFs are committed |
| `docs/security`            | ASVS 5.0 requirement list and secure-by-design checklist (CSV), decisions D11 to D22 (`README.md`)                       |
| `docs/diagrams`            | C4 diagrams (C4-PlantUML sources, rendered PNG/SVG in `c4/out`), design rules, settled assumptions (`README.md`)         |
| `docs/threat-models`       | Source of the threat models (`model.mjs`), generator, OWASP Threat Dragon file, CSV of all threats                       |
| `docs/OWASP-*.pdf`         | OWASP Secure-by-Design Framework v0.5 and ASVS 5.0.0, the references for the security work (CC BY-SA 4.0)                |
| `.github`                  | CI (lint, tests, build, image, Trivy) and Dependabot; runs only on GitHub                                                |
| `python-prototype`         | The first version (Python/FastAPI) with its history; kept out of lint, format and the image                              |

## Branches and remotes

- `origin` is the self-hosted Gitea (`rac/eg-aa`), the working remote. Small steps are pushed
  here, so work can continue on the other machine. Coding agents push only here.
- One branch: `main`. It holds eg-aa v2 (TypeScript) and, in `python-prototype/`, the Python
  prototype with its full history (`akhlas2/eg-aa` `main`, joined on 03.12.). Work goes straight
  onto `main`: there is one developer, no reviewer and no CI runner, so feature branches only add
  a merge step. A short-lived branch is still fine for a large change that might be thrown away.
- Before starting on either machine, run `git pull --ff-only`, so the two machines never create
  merge commits on `main`.
- The team's public GitHub repository (team decision, 10.12.): its `main` stays the Python
  prototype; the user's branch `restructure/typescript-v2` holds eg-aa v2, and that is what gets
  deployed. The user publishes by hand when bigger progress is ready:
  `git push github main:restructure/typescript-v2` (the Windows clone has the `github` remote).
  Coding agents never push there.
- History: the secure-by-design review came in through Gitea pull request #1 (27.11.). The Gitea
  branch `restructure/typescript-v2` was fast-forwarded into `main` and deleted on 10.12.

## Run locally

Needs Node 26, pnpm 11 and Docker. Copy `apps/api/.env.example` to `apps/api/.env` and add the
OctoMesh client ID and secret (from the course, through a safe channel; never commit them).

```sh
pnpm install
pnpm data:check          # login works? 16 points, 36 registers
pnpm data:history        # whole history from 10.11.2024, a few minutes
pnpm data:import         # one day (default: yesterday; complete after 20:00 UTC)
pnpm data:aggregate 2024-11-10   # rebuild daily totals if needed
pnpm dev                 # database + migrations, API :3000, dashboard :5173
```

The `data:*` commands start the database, apply migrations and build the API themselves. The
README lists all scripts.

Day to day, `pnpm dev` alone is enough. On a fresh clone it creates `apps/api/.env` from the
example (without OctoMesh credentials, so the dashboard starts but imports need them added).

Forecast and trading locally: `pnpm sim` starts the partner simulator; `apps/api/.env` needs the
AIT and IMC settings of `.env.example` (local test keys); then `pnpm sim:ctl open <day>`,
`pnpm trading:forecast <day>`, `pnpm trading:run <day>`, `pnpm sim:ctl close <day>`. The walkthrough
with all scenarios is in `apps/partner-sim/README.md`. The dashboard page "Forecast & trading"
shows the result (admins only).

Checks: `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test` (93 tests),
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
- **Lab of 11.12.** (requirements in the lab, also in `docs/architecture.pdf` section 2.1):
  dashboard running in the FH cluster (waiting: the first kubeconfig link expired, a new one was
  requested from the Infra team on 10.12.; deployment is kept as late as allowed); local
  simulation of the trading platform(s) (done); preliminary plan of the further steps (done:
  roadmap in `architecture.pdf`); finished application design (done: v1.0); data-flow diagram
  with threat model (done: `security-concept.pdf` v2).
- **Decided 10.12.:** own login for predetermined users instead of the OctoMesh login (D14; groups
  cannot create OctoMesh users or clients); D11 to D22 accepted; the team's GitHub `main` stays
  the Python prototype and the user's branch holds eg-aa v2, which is what gets deployed.

## Security by design (started 27.11.2026)

The work was done on the branch `security-by-design` and merged into `main` through Gitea pull
request #1 on 27.11. (the branch is deleted). It follows the process of the OWASP Secure-by-Design Framework (section 2.1). Status:

| Step                                                     | Status                 | Where                                                        |
| -------------------------------------------------------- | ---------------------- | ------------------------------------------------------------ |
| 1. Scope and conventions                                 | done                   | this section                                                 |
| 2. Security requirements (ASVS)                          | done                   | `docs/security/asvs-l1.csv`                                  |
| 3. Architecture views (C4)                               | done, team review open | `docs/diagrams`                                              |
| 4. SbD checklist and decision proposals                  | done                   | `docs/security/sbd-checklist.csv`, `docs/security/README.md` |
| 5. Threat model and DFD per high-risk component          | done (10.12.)          | `docs/threat-models`, `docs/security-concept.pdf` v2         |
| 6. Team review, then Security Board                      | open                   |                                                              |
| 7. Implement and verify (ASVS tests in CI)               | open                   |                                                              |
| 8. Repeat on design changes (e.g. trades in billing, M4) | open                   |                                                              |

**Decisions taken (27.11.):**

- ASVS target: all 70 level-1 requirements (the lecturer says level 1 is enough) plus 9 level-2
  items that match our threats or a course test (list in `docs/security/README.md`).
- Tools must be free and open source: C4-PlantUML for architecture views, OWASP Threat Dragon for
  the threat-model DFDs (STRIDE; LINDDUN for personal data), later Trivy (SBOM, scans) and
  gitleaks (secrets in the history).
- Everything runs locally for now: no CI runner, no deployment. Spreading work to runners comes
  later and is itself a design change (a runner executes repository code and sees secrets).
- Components that get their own threat model: EG REST API with login and authorization; day-ahead
  position and trading; member billing; own meters (later). Secrets, database and audit log,
  supply chain and observability are covered once, by the checklist.

**Results so far:**

- ASVS: 79 requirements; 16 done, 10 partly, 25 missing (mostly login and sessions, M3),
  18 external (OctoMesh or Infra team), 10 not applicable.
- SbD checklist: 13 Yes, 19 No, 4 N-A; score 48; all 7 critical controls are No, so the design
  must go to the Security Board. Strong: service design and data flow. Weakest: access control
  and incident readiness.
- Proposed decisions D11 to D21 (table in `docs/security/README.md`); doable now without new
  features: D11 network policy, D12 one Secret per workload and database roles, D13
  deny-by-default routes, D18 supply chain, D19 incident runbook, D21 process separation.
- Findings in the code worth knowing: the app connects to PostgreSQL as the image's bootstrap
  superuser; every workload gets every secret (`envFrom: eg-aa-secrets`); a route without
  `@Roles` is open to any logged-in caller (`auth.guard.ts`); the API process loads the OctoMesh,
  AIT and IMC clients (`app.module.ts`); the request log would contain the OIDC callback's
  `code` and `state`; `.github/workflows/ci.yml` pins actions by tag (the March 2026 Trivy
  compromise, CVE-2026-33634, rewrote exactly such tags).
- The C4 diagrams show the target design; `docs/diagrams/README.md` lists the design rules, how
  the code differs today, and **seven assumptions the team must confirm** (member login via
  OctoMesh, forecast and trading as separate jobs, sessions in PostgreSQL, image registry,
  location of AIT and IMC, AIT data product, backup target).

## What is verified

- Import against the real OctoMesh: complete except the first day (10.11.2024: the simulation
  starts at 01:00 Vienna time and has no distribution that day). Re-import changes nothing.
- Distribution rule Σ G.03 = Σ (G.01T − P.01T) holds on every day (difference < 0.001 kWh).
- Raw readings, API and report agree (checked for 21.06.2026; offer and demand days 194 / 551;
  D 64.6 %, U 20.6 %, both inside the preset's ranges D 55–75 %, U 12–35 %).
- Forecast and trading against the partner simulator (10.12.): six delivery days through the
  real jobs: settlement with correction before close and refused change after close, retries on a
  flaky platform with one position created (plus an automated test for a lost answer: the retry
  with the same key gets the stored position), implausible forecast replaced by the fallback, market
  closed before submission, rejection with reason, open position. Not yet against the real AIT
  and IMC services.
- The local database holds the simulated forecasts, positions and trades of 11.–16.12.2026 from
  that run (demo data). Delete them (tables `trade`, `position`, `forecast`) before the jobs talk
  to the real platforms, otherwise those days count as already traded.
- **Not verified yet:** comparison with sums OctoMesh computes itself (next step 2).

## Next steps

1. **Before the first deployment** (roadmap 12.–18.12. in `architecture.pdf`): own login with
   deny-by-default routes (D13, D14, design in `architecture.pdf` section 6.3); one Secret per
   workload and database roles (D12); `/healthz` and `OTEL_SERVICE_NAME` (D20); supply chain
   (D18). Then deploy with the new kubeconfig. Ask the lecturers and the Infra team: network
   policy (D11), CI/CD template and registry, how communities reach the three platforms, whether
   the AIT data product is still required.
   - Open the Threat Dragon file once (`docs/threat-models/eg-aa.threat-model.json`); it was
     generated but not yet opened in the app.
   - Connect the forecast and trading jobs to the real AIT and IMC services when their URLs and
     keys arrive (Integration 2, ~18.12.); the simulator stays for tests.
2. **Cross-check against OctoMesh's own sums.** The rollup archives `ec0000000000000000000a02`
   to `a06` hold sums per hour, day, week, month and year. Plan: one test request to confirm the
   archive IDs, column names and whether day boundaries are UTC or Vienna time; then the monthly
   sums (about 900 rows, one request) per register against our data, summed locally with the same
   boundaries; daily sums (about 27 requests) only for months that differ. Small compared with
   the history import (about 2,600 requests).
3. **Deployment path.** The repository setup is settled (10.12.): Gitea `main` is the working
   copy; the user's GitHub branch `restructure/typescript-v2` is the published copy and the one
   that gets deployed (section "Branches and remotes"). The cluster cannot reach a home network,
   and the course example builds images to `ghcr.io`; ask the Infra team what their template
   needs, including which repository and branch it builds from.
4. Overdue items above, then Labor 4b.
5. Optional: own simulated metering points (course page 4, "Eigene simulierte Zählpunkte"; values
   appear the morning after the day they are set up).

## Rules

- Credentials never go into the repository, a chat, a ticket or an AI conversation, and are not
  shared within the group (course rule). `.env`, kubeconfigs and `deploy/k8s/*.env` are
  git-ignored; check `git status` before every commit.
- No push and no deployment to the shared cluster without an explicit decision of the team.
- Push only to `origin` (Gitea), and only with the user's OK. Never push to the public GitHub
  repository; the user does that by hand.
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

- The user works on two machines, Windows (PowerShell and Git Bash) and macOS, kept in sync
  through Gitea: `git pull --ff-only` before starting, push `main` to `origin` when done. Shell heredocs and `sed`
  mangle backslashes: edit LaTeX and other backslash-heavy files with a file-edit tool.
- Prisma 7 uses the `prisma-client` generator (output `apps/api/src/generated/prisma`,
  git-ignored, created by `prisma generate`) and `prisma.config.ts`.
- TypeScript stays on 6.0 until the Nest CLI and typescript-eslint support 7.
- Chart colours are tokens in `apps/web/src/styles.css` (light and dark, checked for colour-vision
  deficiencies): consumption and demand blue, production and offer orange, covered aqua.
- `origin` is the self-hosted Gitea (1.26). Gitea Actions runs `.github/workflows/ci.yml` but has
  no runner, so runs stay queued; the workflow triggers on pushes to `main` and on pull requests,
  so with work going straight onto `main` every push queues a run. To stop that, untick Actions in
  the repository settings.
- Diagrams: `bash docs/diagrams/render.sh` renders the C4 views with the PlantUML Docker image
  (pinned by digest, no network access). `docs/` is excluded from Prettier.
- Reading the OWASP PDFs on a Mac without poppler: macOS PDFKit through `osascript -l JavaScript`
  extracts the text (no install needed).

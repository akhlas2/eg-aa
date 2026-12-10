# Architecture diagrams (C4)

C4 views of eg-aa, written as text with [C4-PlantUML](https://github.com/plantuml-stdlib/C4-PlantUML)
(MIT licence, part of PlantUML's standard library). They show the **target design** with its
security controls; colours show how far each part is built.

| File                          | C4 level   | Shows                                                                        |
| ----------------------------- | ---------- | ---------------------------------------------------------------------------- |
| `c4/01-context.puml`          | 1 Context  | eg-aa, its users and the neighbouring systems                                |
| `c4/02-container.puml`        | 2 Container | API, dashboard, database and one container per job, with trust boundaries, protocols and credentials |
| `c4/03-component-backend.puml` | 3 Component | Modules of the backend image, split into API process, job processes and shared core |
| `c4/04-deployment.puml`       | Deployment | Namespace, pods, Secrets, database roles and allowed destinations per workload |
| `c4/eg-aa-style.iuml`         |            | Shared colours, tags and legend                                              |

Legend, as in the other eg-aa documents: green built, yellow partly built, red planned (dashed
border) or to clarify (dotted border), blue external. Red dashed frames are trust boundaries
TB1 to TB5 (same numbers as in `docs/security-concept.pdf`). Red arrows carry personal data.
D11 to D21 refer to the proposed decisions in `docs/security/README.md`.

## Render

```sh
bash docs/diagrams/render.sh    # needs Docker; writes c4/out/*.svg and *.png
```

The script uses the PlantUML image pinned by digest and runs it without network access.

## Element IDs

The same IDs are used in every view and should be used for the elements of the data-flow
diagrams in OWASP Threat Dragon, so that threats, C4 elements and ASVS requirements can be
traced to each other.

| ID                                       | Element                                                |
| ---------------------------------------- | ------------------------------------------------------ |
| `admin`, `member`, `lecturers`           | People                                                 |
| `spa`                                    | Web dashboard (in the browser)                         |
| `api`                                    | API application                                        |
| `db`                                     | PostgreSQL database                                    |
| `job_import`, `job_report`, `job_forecast`, `job_trading`, `job_billing`, `job_migrate` | Scheduled jobs, one per external credential |
| `octo_id`, `octo_gql`, `octo_adapter`    | OctoMesh identity, GraphQL interface, adapter routes   |
| `ait`, `imc`, `dash0`                    | AIT forecast, IMC trading, dash0                       |
| `operator`, `k8s_api`, `registry`        | Team member deploying, Kubernetes API server, image registry (deployment view) |

Components in the backend view use their own IDs (`edge`, `auth`, `guard`, `static`, `runner`,
`importer`, `octo_client`, `position`, `trading`, `billing`, `audit`, `data_access`, ...); see
`c4/03-component-backend.puml`.

## Design rules shown in the diagrams

These are the security properties the design must keep. Each threat model checks them for its
component.

1. **One way in.** Only the ingress is reachable from outside; the namespace denies all other
   traffic, in and out (D11).
2. **The browser holds no tokens.** It gets only an opaque `__Host-` session cookie; the login
   code is exchanged by the backend (D14).
3. **The API holds no partner credentials.** It talks only to the database, OctoMesh identity
   and dash0. Calls to OctoMesh data, AIT and IMC happen in jobs only (D21).
4. **One external credential per job.** Each CronJob gets its own Secret with exactly the
   credential it needs; a leak in one job does not expose the others (D12, D21).
5. **Only the migration job changes the schema.** The app role `eg_app` reads and writes data,
   and may only insert into the audit log (D12).
6. **Personal data stays inside.** Red arrows end in the browser of the member it belongs to,
   in eg-aa's database or at OctoMesh; never at AIT, IMC or dash0.
7. **All decisions on the server.** Roles, member scope and validation are enforced in the
   backend; the dashboard only hides what a role cannot use.

## Differences from the current code

The diagrams show the target. Where the code differs today:

- The API process also loads the OctoMesh, AIT and IMC clients (`apps/api/src/app.module.ts`
  imports `ImportModule`, `ForecastModule`, `TradingModule` and `PositionModule`), and every
  workload receives every secret. Rules 3 and 4 need D12 and D21.
- `forecast-and-position` is one CronJob today and would need both the AIT and the IMC key. The
  target splits it into `forecast-position` (AIT) and `trading` (IMC); the position stored in
  the database is the hand-over between them.
- The application connects to PostgreSQL as the bootstrap superuser; `eg_app` and `eg_owner`
  do not exist yet (D12).

## Review notes (27 November 2026)

Fixed in the first review:

- The migration job sat inside the frame "jobs with role `eg_app`" although it is the only
  workload with `eg_owner`; it now stands on its own.
- Missing flows added: the API delivers the app files to the browser; the forecast, trading and
  own-meter jobs write to the database (the stored position is the hand-over between forecast
  and trading); OAuth tokens for the jobs come from OctoMesh identity.
- Backend view: a trading service between job runner and IMC client, write paths of import,
  position and billing, login events to the audit log, and the dashboard files.
- Deployment view: the operator path (personal kubeconfig over the FH VPN to the Kubernetes API)
  and the image registry. Both are attack paths: whoever controls them controls every workload.

Assumptions in the diagrams that the team still has to confirm:

1. **Members log in with OctoMesh users.** Still open in the security concept (question 2 for
   the Security Board). With eg-aa accounts, passwords become our job (ASVS V6.2 to V6.4).
2. **Forecast and trading are separate jobs** (D21), handing over through the stored position.
3. **Sessions are stored in PostgreSQL**, not in memory, so both API replicas share them.
4. **Image registry:** `ghcr.io` as in `deploy/README.md`, or whatever the Infra template uses.
5. **Where AIT and IMC run:** in other namespaces of the same cluster or elsewhere; the network
   policy (D11) has to allow exactly those destinations.
6. **AIT data product:** shown as "to clarify"; drop it if the course no longer requires it.
7. **Backup target** for D15: a backup on the same node as the database does not survive the node.

The backend view is the busiest. If it is too dense for slides, split it into one view per
process type (API process, job processes).

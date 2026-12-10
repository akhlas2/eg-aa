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
| `c4/05-local-simulation.puml` | Container  | Local simulation: eg-aa's jobs against the partner simulator (AIT stand-in, three IMC platforms), D22 |
| `c4/eg-aa-style.iuml`         |            | Shared colours, tags and legend                                              |

Legend, as in the other eg-aa documents: green built, yellow partly built, red planned (dashed
border) or to clarify (dotted border), blue external. Red dashed frames are trust boundaries
TB1 to TB5 (same numbers as in `docs/security-concept.pdf`). Red arrows carry personal data.
D1 to D22 refer to the decisions in `docs/architecture.pdf` (D11 to D22 accepted on 10 December 2026).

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
| `sim_ait`, `sim_a`, `sim_b`, `sim_c`, `sim_eg` | Partner simulator, local only: AIT stand-in, platforms A to C, simulated communities |

Components in the backend view use their own IDs (`edge`, `auth`, `guard`, `static`, `runner`,
`importer`, `octo_client`, `position`, `trading`, `billing`, `accounts`, `audit`, `data_access`,
...); see `c4/03-component-backend.puml`.

## Design rules shown in the diagrams

These are the security properties the design must keep. Each threat model checks them for its
component.

1. **One way in.** Only the ingress is reachable from outside; the namespace denies all other
   traffic, in and out (D11).
2. **The browser holds no tokens.** It gets only an opaque `__Host-` session cookie; the
   password is checked by the backend against an Argon2id hash (D14).
3. **The API holds no partner credentials.** It talks only to the database and the
   OpenTelemetry collector. Calls to OctoMesh, AIT and IMC happen in jobs only (D21).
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

- The API process no longer loads the AIT and IMC clients (done 10.12.: it reads positions and
  trades through `TradingReadModule`), but it still loads the OctoMesh client with `ImportModule`.
  All job processes share one module tree, and every workload still receives every secret
  (`envFrom: eg-aa-secrets`), so rules 3 and 4 still need D12 and the rest of D21.
- Forecast and trading are separate jobs since 10.12. (`forecast-position` with the AIT key,
  `trading` with the IMC key); the stored position is the hand-over between them.
- The application connects to PostgreSQL as the bootstrap superuser; `eg_app` and `eg_owner`
  do not exist yet (D12).
- Login is not built yet, so the API rejects every request outside development mode (D14); the
  liveness route is still `/health` instead of `/healthz` (D20).
- View 5: the partner simulator runs as one local Node process (`pnpm sim`), not yet in Docker
  Compose; PostgreSQL runs in Docker Compose as before.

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

## Update (10 December 2026)

The seven assumptions of the first review, as settled with the team:

1. **Login: changed.** People log in with eg-aa accounts for predetermined users, not with
   OctoMesh users (D14). Groups may not create users or clients in OctoMesh (course page 2), so
   the OctoMesh login would depend on the lecturers. Passwords are now our job (ASVS V6).
2. **Forecast and trading are separate jobs** (D21), handing over through the stored position:
   confirmed.
3. **Sessions are stored in PostgreSQL**, so both API replicas share them: confirmed.
4. **Image registry:** still open; it depends on the Infra template. Deployment waits for a new
   kubeconfig anyway.
5. **Where AIT and IMC run:** in their own namespaces of the same cluster (course page 7); the
   network policy (D11) allows exactly those.
6. **AIT data product:** still "to clarify"; asked at the lab on 11.12.
7. **Backup target:** none in the cluster (local-path volumes on one node, no backup). Recorded as
   an accepted risk until backup and restore with the Infra team at M4 (D15).

Diagram changes: the OctoMesh login flows are gone (context, container, component and
deployment views); the import job gets its token from OctoMesh identity; account administration
jobs are in the component view; AIT is at contract v1.0; dash0 telemetry goes through the cluster's
OpenTelemetry collector; view 5 shows the local simulation.

The backend view is the busiest. If it is too dense for slides, split it into one view per
process type (API process, job processes).

# Security requirements and design review

| File                | Process step | What it answers                                                      |
| ------------------- | ------------ | -------------------------------------------------------------------- |
| `asvs-l1.csv`       | 2            | Which ASVS requirements apply, and does the implementation meet them? |
| `sbd-checklist.csv` | 4            | Does the design contain the controls of the OWASP SbD checklist?     |

Both files are comma-separated UTF-8. In Excel with German regional settings, open them with
Data, From Text/CSV, otherwise every row ends up in one column.

## ASVS requirements (`asvs-l1.csv`)

`asvs-l1.csv` lists the security requirements eg-aa is checked against, together with each
one's current status. The threat models and the security tests are traced back to them.

- **Scope:** all 70 level-1 requirements of OWASP ASVS 5.0.0 (the course requires level 1), plus
  9 level-2 requirements chosen because they cover our own threats or a mandatory course test
  (table below).
- **Basis:** code review of commit `d976e53` on 27 November 2026. Statuses come from reading code
  and manifests, not from runtime tests. Re-check them after every larger change.
- **Requirement texts** are short paraphrases. The full wording is in
  `docs/OWASP_Application_Security_Verification_Standard_5.0.0_en.pdf` (OWASP, CC BY-SA 4.0).

### Level-2 requirements included

| ASVS           | Why                                                                 |
| -------------- | ------------------------------------------------------------------- |
| 16.3.1, 16.3.2 | Course test: a foreign token is rejected _and recorded_; V16 has no level-1 requirement at all |
| 16.4.2         | The audit log must not be changeable by the application (T9)       |
| 8.4.1          | Course test: token of another community (T3)                        |
| 6.8.2, 10.3.1  | Login via OctoMesh: token signature and audience (T3)               |
| 13.3.2         | Least privilege for secrets (T12)                                   |
| 12.3.1         | TLS on every connection, including PostgreSQL (T7)                  |
| 15.1.2         | SBOM, part of the assignment                                        |

### Columns

| Column        | Meaning                                                                  |
| ------------- | ------------------------------------------------------------------------ |
| `id`, `level` | ASVS requirement number and level                                        |
| `component`   | Where it applies (component names as in `docs/architecture.pdf`)         |
| `status`      | See below                                                                |
| `evidence`    | Where it is implemented, or why it does not apply                        |
| `action`      | What remains to be done                                                  |
| `threats`     | Threat IDs from `docs/security-concept.pdf` (T1 to T20)                  |
| `when`        | `now` (needs no new feature), `4b` (Labor 4b), `M3`, `M4`                |

Status values:

- `done`: in place in the code or configuration.
- `partly`: in place for some parts; the action names the rest.
- `missing`: not in place yet, including work that is only planned.
- `external`: applies to the overall system but is the responsibility of OctoMesh (lecturers)
  or the Infra team; to be confirmed with them and recorded.
- `n/a`: does not apply to eg-aa; the evidence says why.

### Summary (27 November 2026)

| Status   | Level 1 | Level 2 | Total |
| -------- | ------: | ------: | ----: |
| done     |      15 |       1 |    16 |
| partly   |       8 |       2 |    10 |
| missing  |      19 |       6 |    25 |
| external |      18 |       0 |    18 |
| n/a      |      10 |       0 |    10 |
| total    |      70 |       9 |    79 |

Most `missing` items belong to the login and session (V7, V9, V10.3), which is planned for M3.
Items marked `now` need no new feature and can be fixed before then:

- 8.2.1: deny routes without `@Roles` by default.
- 13.3.2, 6.3.2, 16.4.2: one Secret per workload; separate database roles instead of the
  bootstrap superuser; insert-only audit log.
- 15.1.1, 15.1.2, 15.2.1: documented remediation time frames, SBOM, local scans.

The `external` items (password rules, brute-force protection and the authorization server at
OctoMesh; TLS settings and certificates at the ingress) become questions for the lecturers and
the Infra team.

## Secure-by-design checklist (`sbd-checklist.csv`)

The 36 controls of the review checklist in the OWASP Secure-by-Design Framework v0.5
(section 4.3), answered for the whole system. Control texts are short paraphrases; the full
wording is in `docs/OWASP-Secure-by-Design-Framework-v0.5.pdf` (OWASP, CC BY-SA 4.0).

- **Design, not code.** `Yes` means the control is part of the documented design, and
  implemented where the component already exists. Whether the code meets it in detail is the
  job of the ASVS list.
- **Yes, No or N-A only**, as the framework asks. A control that is only partly there is `No`;
  its comment starts with "Partly" and names what exists.
- **Columns** follow the framework (section 4.2): `critical`, `status`, `severity` (for `No`),
  `justification`, `comment`. Added for traceability: `asvs`, `threats`, `decision` (proposed
  decision record, see below) and `when`.

### Result (27 November 2026)

| Status | Count | of which critical |
| ------ | ----: | ----------------: |
| Yes    |    13 |                 0 |
| No     |    19 |                 7 |
| N-A    |     4 |                 0 |

Score as suggested in section 4.4 (No: high 4, medium 2, low 1): **48**. The framework
escalates when any critical control is `No`, when the score reaches 6, or when a trigger
applies (personal data, new external exposure, high business impact). eg-aa meets all three
conditions: **all 7 critical controls are `No`**, so the design goes to the Security Board
together with the threat models.

Strong already: service design and data flow (AS-02 to AS-08, DM-03, DM-06, RR-05, RR-08).
Weakest: access control and secure communication (16 of the 48 points) and incident
readiness (11).

### Proposed decisions (D11 to D21)

Every `No` maps to a proposed decision record. They continue the decisions D1 to D10 in
`docs/architecture.pdf` and are proposals until the team agrees.

| Decision | Topic                                                                                         | Closes                          | When |
| -------- | --------------------------------------------------------------------------------------------- | ------------------------------- | ---- |
| D11      | Default-deny network policy for `grp-eg-aa`, requested from the Infra team                    | AS-01, DM-02, AC-01, MT-04      | now  |
| D12      | One Secret per workload; database roles (migrator, app), insert-only audit log                | AC-03, AC-05, MT-07             | now  |
| D13      | Deny-by-default routes and per-member data scoping                                            | AC-03, MT-04                    | now  |
| D14      | Login: OpenID Connect code flow with PKCE at OctoMesh, backend session, timeouts, MFA for admins | AC-02                        | M3   |
| D15      | PostgreSQL: TLS, daily backup with tested restore, statement timeout, at-rest encryption       | DM-02, RR-06, AC-01             | M3   |
| D16      | Position flow: local intent with idempotency key, correction before close, forecast fallback  | DM-04, RR-02                    | M3   |
| D17      | Retention, owners and GDPR basis per data class                                               | DM-01, DM-05, AC-06, MT-07      | M3   |
| D18      | Supply chain: SBOM, remediation time frames, pinning by hash or digest, local scans          | AC-05, AC-07                    | now  |
| D19      | Incident response runbook and one tabletop exercise                                           | MT-06                           | now  |
| D20      | Operations: rate limit at the edge, alerts, central logs in dash0                             | RR-07, MT-01, MT-02, MT-04      | M3   |
| D21      | Process separation: the API loads no integration clients; one external credential per job (forecast and trading as separate jobs) | AC-03 | now |

D21 came out of the C4 component view (`docs/diagrams/README.md`, differences from the current
code).

Some controls cannot reach `Yes` within the course (for example mTLS through a service mesh on
a cluster we do not operate). For those, the decision records the compensating control and the
residual risk for the Security Board to accept.

# Lab of 11.12.2026: what to point out on each slide

For every slide of `lab1112-presentation.pdf`: the **message** in one line, then what to **point
at** on the slide and what to say about it, in that order. The slides only carry keywords; say the
rest in your own words. About 10 minutes without the demo.

After the slides: background for questions, how to read Threat Dragon, a glossary, a demo script
and likely questions.

## Opening

### Slide 1: Title

**Message:** what today is about.

Say: "Today we show our application design, which we could not present last time, then the
threat model, the trading simulation, where we stand with the cluster, and the plan."

### Slide 2: Today

**Message:** four of the five requirements are done; the cluster waits for access.

1. **The five rows, top to bottom**: today's requirements, in the order of the talk.
2. **Row 1, "(from the last lab)"**: the application design was due last time, but we did not get
   to present it, so it comes first.
3. **Row 4, "waiting"**: the dashboard is not in the cluster yet. The link for our kubeconfig
   expired before we could download it (slide 14).

## 1 Application design

### Slide 3: The system and its neighbours

**Message:** who uses eg-aa and which systems it talks to.

1. **eg-aa** (yellow box, left): our system. Yellow means partly built. It imports and checks
   readings, computes the daily balance, forecasts and trades, and will bill the members.
2. **EG member and EG admin** (top): the two kinds of users. A member sees only their own data;
   the admin runs the community.
3. **OctoMesh** (right): our data source for master data and 15-minute readings. The admin
   maintains the master data there directly.
4. **AIT forecast service and IMC trading platforms** (bottom and middle): the other teams. We ask
   AIT for tomorrow's forecast and submit one position per day to a platform.
5. **dash0**: logs and traces, run by the Infra team.
6. **Red arrows**: they carry personal data: the logins of members and admins (the admin sees all
   members' data), the master data in OctoMesh, and the gap reports to the lecturers, which name
   a member's meter. eg-aa sends no personal data to AIT or the platforms.

### Slide 4: Components and build status

**Message:** what eg-aa is made of and how much is built. New since Lab 4a: forecast and trading.

1. **Legend** (bottom): green built, yellow partly, red still to build, blue external.
2. **Left column**: the request path from the browser through the ingress and the dashboard to the
   REST API and the audit log. The ingress is yellow: manifests ready, not deployed yet. The
   dashboard is green, now with forecast and trading pages. The API is yellow: roles are checked,
   the login comes next week.
3. **Second column**: import and validation of the readings is green (Lab 4a); master data and
   the data-quality checks are partly done.
4. **Third column**: daily balance green (Lab 4a). Day-ahead position green: built now, one per
   day; the dashed arrow, evaluating it against the actual values, comes in M4. Member billing
   red (M3).
5. **Fourth column, the change since Lab 4a**: forecast client and trading client are new and
   yellow: built and tested against our simulator, the real AIT and IMC still to connect. Still
   red: the data product for AIT and our own meters.
6. **Right, blue**: AIT and IMC, simulated for now.
7. **Bottom**: PostgreSQL green; the scheduled jobs yellow: import, forecast and trading run,
   billing comes next.

### Slide 5: Key decisions

**Message:** four decisions shape the design.

1. **Own login**: a login through OctoMesh would need OctoMesh users and a login client, and
   groups may not create either (course page 2). So we manage accounts ourselves, only for
   predetermined users, without sign-up. Built next week.
2. **Exactly one position per delivery day**: with an idempotency key, so a retry never trades
   twice.
3. **Simulator first**: the real services are not reachable yet. The simulator speaks the same
   interfaces, so going live means changing a URL and a key.
4. **12 new decisions, most from the security review**: we reviewed the design with the OWASP
   Secure-by-Design process, and every gap became a decision. Example: D11 asks the Infra team for
   a network policy. Not all twelve are security decisions: D22, for example, is the simulator.

## 2 Threat model

### Slide 6: How we built it

**Message:** from data flows to threats we can test.

1. **Box 1**: data-flow diagrams: who sends which data to whom, across which trust boundary. One
   overview, three detail views (login, trading, billing) and one view of where personal data
   flows.
2. **Box 2**: for every element and every arrow we asked the six STRIDE questions (spoofing,
   tampering, repudiation, information disclosure, denial of service, elevation of privilege). For
   personal data also the LINDDUN privacy questions.
3. **Box 3**: every threat gets a mitigation and a **negative test**: a test that tries the attack
   and must fail.
4. **Box 4**: everything is generated from one source file, so Threat Dragon, the PDF and the CSV
   always agree.
5. **The numbers**: 5 diagrams, 64 threats, 21 of them high. 19 of the 20 threats of our first
   security concept are carried over; the last one (the data product for AIT) waits until the
   course decides whether that interface stays.

### Slide 7: The overview diagram

**Message:** the whole system, its trust boundaries, and the threats on each part.

1. **Red dashed frames**: trust boundaries. TB1 internet (the users), TB2 our namespace, TB3 the
   other teams, TB4 OctoMesh, TB5 dash0. Everything that crosses a frame must be authenticated and
   checked.
2. **Shapes**: rectangles are external, rounded boxes are processes, a box with lines above and
   below is a data store. Colours as on slide 4.
3. **Small red labels under the elements**, for example `S4 S15` under PostgreSQL: the IDs of the
   threats on that element.
4. **The example on the slide, S4** (framed label under PostgreSQL, line at the bottom): a pod of
   another team could connect to our database, because namespaces are not separated by default and
   the network policy is only requested (high, partly mitigated). The other label there, S15:
   nobody could prove who changed what (the audit log helps).
5. **Example, Scheduled jobs**: S6, one compromised job could use every partner's key (high,
   partly mitigated). Each job already runs as its own pod; next, each gets only its own Secret.
   Today they still share one.
6. **Red arrows**: personal data: browser to cluster, into the database, from OctoMesh, and the
   admin's master data in OctoMesh.

### Slide 8: The trading part in Threat Dragon

**Message:** the same model, in the OWASP tool.

1. **The tool**: this is OWASP Threat Dragon. Our whole model opens there: five diagrams, all 64
   threats. Clicking an element lists its threats.
2. **Left frame (TB2)**: our two jobs, the forecast job (top circle) and the trading job (bottom
   circle), with the stored positions between them. The jobs never talk to each other; the stored
   position is the hand-over.
3. **Right frame (TB3)**: AIT and the trading platform, run by other teams.
4. **Red and black**: red means at least one threat is still open. The trading job is black: its
   threat P5 (a correction after market close) is mitigated.
5. **The example on the right, P12**: why the forecast job is red. If someone took it over, it
   could submit trades. Partly mitigated: it has no code that calls the platform, but today the
   shared Secret still gives it the IMC key; its own Secret comes with D12.
6. **Red arrow to the platform** (PF7): P1, our position could go to a wrong or fake platform; TLS
   and a fixed address are in place, the network policy is missing. The double trade on the same
   arrow (P4) is mitigated.

### Slide 9: Where we stand

**Message:** about a quarter is mitigated; three important open risks come next.

1. **Green, 15 mitigated**: among them four trading risks: double trade (P4), correction after
   close (P5), AIT down (P9), absurd forecast (P11).
2. **Yellow, 22 partly**: started but not finished. Example: each job already runs as its own
   process, but the separate Secrets per job are still missing.
3. **Red, 27 planned**: mostly the login (11, next week) and the member billing (10, not built
   yet).
4. **"Next"**: three of the 16 high risks that are still open, the ones we work on next: attacks
   on the login (guessing passwords, L1); a member reading other members' data by changing an ID
   in the URL (L7); other pods reaching our database (S4, needs the Infra team).

## 3 Local simulation of the trading platforms

### Slide 10: Setup

**Message:** we simulate the partners locally, with the same interfaces as the real services.

1. **Why**: the real AIT and IMC services are not reachable yet, and the course asks for a local
   simulation today.
2. **Picture, outer frame**: everything runs on a developer machine. At the top the dashboard,
   the API and the database; in the middle our two jobs.
3. **Picture, red frame at the bottom**: the simulator (`pnpm sim`) with the AIT stand-in,
   platforms A, B and C, and three simulated communities whose positions fill the market.
4. **"Same contracts"**: AIT v1.0 and IMC v0.3.1, every endpoint a community uses (forecast;
   markets, positions, results, trades). Our code does not know it talks to a simulator.
5. **A, B, C**: with too much offered, A shares in proportion and B takes the cheapest offers
   first. C settles like A but fails on purpose: by default the first two attempts of every
   request fail, and it can also be set to down, slow or refusing, so we can test our error
   handling.
6. **"Going live"**: only the address and the key change.

### Slide 11: One delivery day

**Message:** two jobs and exactly one stored position per day. Follow the arrows left to right.

1. **forecast**: the forecast job asks AIT for tomorrow's net energy (production minus
   consumption).
2. **fallback**, from "Own history": if AIT is down or sends something absurd, we take the same day
   last year from our own data (or the average of the last known days) and mark it as fallback.
3. **decide**, to "Position": positive means offer, negative means demand. Stored exactly once per
   day, with an idempotency key.
4. **hand over** and **submit**: the trading job submits the position. A retry reuses the key, so
   the platform never creates a second one. A new forecast before market close corrects the
   position.
5. **results**, to "Trades": after the market closes and settles, allocation and trades are
   stored.
6. **Bottom line**: retries never create a second trade; after market close the position is final,
   only the results are fetched.

### Slide 12: Six delivery days

**Message:** six test runs on 10.12.: three are mandatory scenarios from the course's community
brief, three are our own additional tests.

1. **Normal day** (course: forecast deficit): 11.12. on platform A, settled: 649 kWh bought for
   €77.83, about half of it from the platform's reserve plant.
2. **AIT down** (course: forecast service down, correction before and after close): also on 11.12.:
   AIT went down, the fallback corrected the position before close, and a change after close was
   refused.
3. **Absurd forecast** (ours): 13.12. on B. AIT sent ten times the usual value; we refused it and
   used the fallback. Settled for €84.58.
4. **Platform flaky** (ours; the platform team's list has it as "double request"): 12.12. on C. It
   failed twice; the retry with the same key created exactly one position. Settled for €76.15,
   mostly from the reserve plant, because the market had far too little supply (200 kWh offered
   against 2,235 kWh of demand). Here the platform failed before storing anything. The harder case,
   stored but the answer lost on the way back, has its own automated test: the simulator's mode
   "lost-answer" stores the position and answers 504; our client retries with the same key and gets
   the stored position back, and a second submission with a new key is refused.
5. **Too late for the market** (ours): 14.12. The market closed before we submitted; recorded as
   failed, with the reason.
6. **Platform refuses** (course: trade rejected): 15.12. on C. Rejected, with the platform's reason.

Add: every position is a demand, because in December the PV systems produce less than the
community consumes. If asked: two more course scenarios, a surplus (exactly one offer) and a zero
position (nothing submitted), were not part of the run; unit tests cover that decision.

### Slide 13: Dashboard

**Message:** the same days in our dashboard.

1. **Tab "Forecast & trading"** (top menu): the new page, for admins only.
2. **Three tiles**: the next position (16 Dec: demand of 661 kWh, submitted to platform A), its
   forecast, and the last result (13 Dec: −€84.58, fully allocated).
3. **The table**: one row per delivery day: forecast, its source, position, platform, status,
   allocation, trades and amount.
4. **Status column**: the scenarios from the slide before: settled, failed, rejected, submitted.
5. **Source column**: "fallback" on 11 and 13 Dec, where AIT was down or absurd.

## 4 Dashboard in the FH cluster

### Slide 14: Dashboard in the FH cluster

**Message:** ready to deploy, blocked by access, and the login comes first.

1. **Green, "Ready"**: the container image (it builds with today's code), the Kubernetes manifests
   for our namespace `grp-eg-aa` at `eg-aa-app.machasing.com`, and monitoring through dash0, which
   the cluster adds to Node.js by itself. We only still set our service names (D20).
2. **Red, "Blocked"**: the download link for our kubeconfig expired before we used it. A new one
   is requested from the Infra team.
3. **Yellow, "First"**: the login, because the cluster address is public. Without it anyone could
   see member data. Login next week, then the deployment.

## 5 Plan

### Slide 15: Plan of the further steps

**Message:** the way to the final demo. Go along the timeline left to right.

1. **Next week**: our own login, separate keys and database roles, first deployment once the
   kubeconfig is there.
2. **About 18.12., Integration 2**: forecast and trading against the real AIT and IMC services
   instead of the simulator.
3. **January**: member billing (M3), our own meters (Labor 4b), the security concept to the
   Security Board.
4. **About 15.01., Integration 3**: the trades go into the member billing.
5. **About 22.01., M4**: compare the positions with the actual values, all test scenarios
   automated, security audit of another community.
6. **About 29.01., M5**: final demo.

## Background for questions

**What was done for today, in short.** `architecture.pdf` v1.0 with C4 views and the decisions
D11 to D22; `security-concept.pdf` v2 with five data-flow diagrams and 64 threats, also as a Threat
Dragon model; a local simulator for AIT and three platforms, the forecast and trading jobs, and a
dashboard page; deployment prepared; roadmap to M5.

**C4.** A way to draw software at zoom levels: context (the system and its neighbours, slide 3),
containers (deployable parts), components (modules inside one part, slide 4) and code. The full
set is in `architecture.pdf`, plus a deployment view.

**Structure** (C4 container view in `architecture.pdf`):

- One container image, but separate processes: the API serves the dashboard and the REST API; each
  job (import, forecast, trading, billing) runs as its own process.
- One key per job: the forecast job has only the AIT key, the trading job only the IMC key. If one
  job is compromised, the attacker gets one key, not all.
- The API is the only part reachable from the internet, so it holds no partner key at all.

**Own login, in detail.** Passwords are stored only as an Argon2id hash (slow on purpose, so
guessing is expensive). Five wrong passwords lock the account for 15 minutes. The session cookie
cannot be read by JavaScript, is only sent over HTTPS and never by other websites. No sign-up: an
admin job creates the accounts. Switching to an OctoMesh login later only replaces the password
check.

**Secure-by-Design process.** List the security requirements (OWASP ASVS, level 1 plus a few of
level 2), check the design against a checklist, turn every gap into a decision, then model the
threats. Examples: D11 network policy, D12 one Secret per workload and separate database roles,
D18 supply-chain checks, D20 logging to dash0.

**Residual risks** (what stays risky because we do not run the cluster): no network boundary
until the policy exists, TLS ends at the ingress, no backup until M4, no multi-factor login.

**Simulator details.** The AIT stand-in answers with the same day last year, with the PV
production off by up to 5 %, and can be switched to down, slow, failing or absurd (ten times the
value). Each platform buys from communities with an
offer and sells to communities with a demand; if offers are short, an expensive **reserve plant**
covers the rest. A sixth day (16.12.) is submitted and waits for the market to close.

**Before the first rollout**, besides the login: separate Secrets and database roles (D12), the
Infra team's registry and CI/CD template, and the history import inside the cluster.

## Reading the threat model in Threat Dragon

The file `docs/threat-models/eg-aa.threat-model.json` holds five diagrams. On the model's start
page they are listed by title; open one to see it.

- **Shapes.** Rectangle = external entity (actor). Circle = process. Two horizontal lines = data
  store. Arrow = data flow. Dashed box = trust boundary.
- **Red outline** on an element or flow: it has at least one open threat. Black: no open threat.
- **Click an element** (or a flow): the panel below shows its properties (for flows also
  protocol, encrypted, public network) and the list of its threats.
- **Each threat** shows its title (starting with its ID, e.g. `L7`), the STRIDE or LINDDUN
  category, severity (High, Medium, Low) and status (Open or Mitigated). "Open" covers both our
  "partly" and "planned". Open it to read the description, which ends with the ASVS
  requirements, the decisions, the v1 threat and the negative test, and the mitigation.
- **Out of scope**: elements run by the Infra team (ingress, Kubernetes API, collector) are marked
  out of scope with the reason; only their interfaces to us matter.
- **Report**: Threat Dragon can print a report of all threats per diagram; that is the same
  content as the tables in `security-concept.pdf`.
- Don't edit in Threat Dragon: the file is generated from `docs/threat-models/model.mjs`; changes
  go there, then `node docs/threat-models/build.mjs`.

One example to show live: open "Level 1: login and authorization", click "Data APIs with member
scope", open threat L7. Category information disclosure, severity high, status open; mitigation:
member scope in every query; test: member A asks for member B's metering point and gets 404 plus
an audit entry.

## Glossary

| Term | Meaning |
| --- | --- |
| DFD | Data-flow diagram: who sends which data to whom, across which trust boundary |
| STRIDE | Six threat questions: **S**poofing (pretending to be someone), **T**ampering (changing data), **R**epudiation (denying an action), **I**nformation disclosure (leaking data), **D**enial of service, **E**levation of privilege (getting more rights) |
| LINDDUN | Seven privacy questions: linking, identifying, non-repudiation, detecting, data disclosure, unawareness, non-compliance |
| ASVS | OWASP's list of security requirements; level 1 is the minimum the course asks for |
| Trust boundary | Where trust changes; anything crossing it is checked |
| Negative test | A test that performs the attack or failure and expects it to be stopped |
| Idempotency key | A unique key sent with a request; repeating the request with the same key does not repeat the effect |
| Market close | Deadline after which positions for a delivery day can no longer change |
| Allocation | How much of a submitted position the platform actually trades |
| Reserve plant | The platform's expensive backup generator that covers missing supply |
| Pro rata | Shared in proportion to the size of each position |
| Fallback forecast | Our own estimate (same day last year) when AIT fails or is implausible |
| Distribution D+1 | OctoMesh computes, the evening after a day, how the community's PV energy was shared |
| Argon2id | Slow, memory-hard password hash; makes guessing passwords expensive |
| IDOR | Insecure direct object reference: changing an ID in a request to read someone else's data |
| CSRF | Cross-site request forgery: another website makes your browser send a request to us |
| Network policy | Kubernetes firewall rule between pods and namespaces |
| CronJob | Kubernetes job that runs on a schedule, e.g. our trading job every 15 minutes |
| Ingress | The cluster's public entry point; here with the certificate for `*.machasing.com` |

## Demo script (optional, about 3 minutes)

Before the lab: start the simulator (`pnpm sim`), the API and the dashboard (`pnpm dev`), and make
sure `apps/api/.env` has the AIT and IMC lines from `.env.example`. The six days from 10.12. are
already in the local database.

```sh
pnpm sim:ctl open 2026-12-18 undersupply --platform A    # a fresh market
pnpm trading:forecast 2026-12-18                         # forecast from AIT, position decided
pnpm trading:run 2026-12-18                              # submitted
pnpm sim:ctl close 2026-12-18 --platform A               # the platform closes and settles
pnpm trading:run 2026-12-18                              # allocation and trades stored
```

Then reload the dashboard page "Forecast & trading": the new day appears on top. For a failure
case: `pnpm sim:ctl ait-mode down` before the forecast shows the fallback with its reason.

## Likely questions

- **"Why a simulator and not the real platforms?"** They are not reachable for us yet, and the
  course explicitly asks for a local simulation today. Our client uses the shared contract, so
  connecting a real platform means changing the URL and key.
- **"Which platform do you use?"** For now one configured platform per run, which is what the
  simulation tested. With the real platforms we use all three: the trading contract has every
  community register on all three with the same community code. That needs a key per platform and
  a rule for which platform gets the day's position, or how it is shared; we settle that for
  Integration 2.
- **"What if the forecast is wrong?"** Before market close a new forecast corrects the position.
  After close the position stays; the deviation is evaluated in M4 against the actual values.
- **"How do you prevent double trades?"** Every position has an idempotency key that is reused on
  every retry, and the database allows only one position per day.
- **"Where do personal data go?"** Only to the member they belong to, our database and OctoMesh.
  AIT gets only the community ID and the day; the platform only one kWh number per day.
- **"Is the dashboard on the cluster?"** Not yet: the kubeconfig link expired, and the login
  comes first because the cluster address is public.
- **"Why own login, isn't that more risk?"** Yes, passwords are now our job, which is why we
  designed it along ASVS level 1. The alternative depends on the lecturers. We can switch later.

# Labor 4a: talking points for the slides

Notes for presenting `lab4a-presentation.pdf` (27.11.2026). One section per slide.

## What was done (short version)

1. Reviewed the first prototype and restructured it into this project (`eg-aa-v2`).
2. TypeScript stack: NestJS backend with PostgreSQL, React dashboard, Kubernetes manifests
   (ready, not deployed).
3. Connected to OctoMesh with the team's service login; imported two years of data (746 days).
4. Built the daily balance (Tagesbilanz), the Lab 4a task in the course plan.
5. Documents: architecture with diagrams, security concept, community report, these slides.

## Slide by slide

**1. Title.** "We are team eg-aa; I'll show how we covered the four goals of today's lab."

**2. The four goals of Labor 4a.** The main slide.

- All four goals are done, plus the course's own Lab 4a task: read the distribution D+1 and
  derive the daily balance.
- The "Where" column shows where each goal lives.
- Say openly: everything runs locally, nothing is on the cluster yet. That was a decision: test
  first, deploy later.

**3. The simulated community.**

- The lecturers created the community on OctoMesh (preset GEWERBEPARK). For us, "setting it up"
  meant understanding it, documenting it and reading its data.
- 17 members: 12 consumers and 4 PV systems of 100 kWp each, 36 data series.
- Every morning the simulation computes the previous day.
- Every evening the distribution shares the PV energy among the members, as the grid operator
  does for a real community.
- No weather and no random variation yet.

**4. Our local copy.**

- We don't query OctoMesh for every chart. A daily import copies the 15-minute values into our
  database and checks them. Corrections become new revisions instead of overwriting.
- Then: daily totals, REST API, dashboard.
- 2.58 million values; re-running the import changes nothing.
- "Why copy at all?" Faster, OctoMesh is shared by all teams, and billing later needs data that
  doesn't change underneath it.

**5. Data quality.**

- Complete except the first day: the simulation started at 01:00 Vienna time and had no
  distribution that day.
- All values have quality L1 (measured). L2 is interpolated, L3 estimated; only L1 and L2 may be
  billed.
- The days of the time change (92 or 100 quarter-hours) are handled.
- The distribution rule holds on every day: covered energy = fed-in energy − surplus.

**6. Energy per month.**

- Blue, consumption: constant, about 44 MWh a month.
- Orange, PV production: follows the seasons, 24 to 47 MWh a month.
- Green, covered: the part of consumption the community's own PV covers in the same
  quarter-hour. Always below both, because PV can't cover consumption at night.

**7. Key figures against the preset.**

- D (coverage): share of consumption the community covers. About 50 % in winter, 80 % in summer,
  64.6 % overall.
- U (surplus ratio): share of fed-in PV energy that found no consumer. 20.6 % overall.
- Both lie inside the ranges the course gives for our preset: we read the data correctly.
- 2025 and 2026 look identical: the simulation is deterministic for now.

**8. Daily balance: offer or demand.** The core Lab 4a task.

- Surplus = PV energy left over; shortfall = consumption the community couldn't cover;
  net = surplus − shortfall.
- Net > 0: offer (we could sell); net < 0: demand (we have to buy).
- 194 offer days and 551 demand days; offers only from May to August. A business park consumes
  more than 400 kWp of PV produce.
- Later this goes per day to the trading platform (IMC) as an offer or a demand.

**9. Typical days.**

- Consumption is low at night and jumps to about 30 kWh per quarter-hour during business hours
  (8:00 to 19:00).
- PV is a bell curve; the green area is the covered part.
- In summer PV exceeds consumption around noon: that is the surplus. In winter the PV day is
  short.

**10–11. Dashboard.**

- If possible, demo it live: `pnpm dev` in `eg-aa-v2` (starts the database too; Docker Desktop must be running).
- Overview: status, last import, last 30 days.
- Daily balance: pick a time range, net per day.
- Energy profiles: monthly charts, key figures against the preset's ranges, 15-minute profile of
  any day.
- Every chart also has a table view.

**12. Interface: OctoMesh GraphQL.**

- We log in as a service (OAuth2 client credentials); the token stays in memory only.
- Questions go to GraphQL. Errors arrive with HTTP 200, so we always check the `errors` field.
- Data model: members, metering points, one "anchor" per meter and register, prices, a
  15-minute archive and archives with hourly to yearly sums.

**13. Reading one day.**

- One query per Vienna day: 36 × 96 = 3,456 rows, read in four pages.
- Pitfalls: days are Vienna days expressed in UTC; the days of the time change have 92 or 100
  quarter-hours; the `timestamp` field is the end of the quarter-hour, not the start.

**14. Application diagram: context.**

- eg-aa in the middle.
- OctoMesh: data source and master data.
- AIT: forecast service for the next day.
- IMC: trading platform for offers and demands.
- dash0: monitoring, run by the Infra team.
- Users: admins and members.

**15. Components and build status.**

- Green, done: import, daily balance, audit log, database.
- Yellow, partly: dashboard, API, quality checks, position rule.
- Red, to build: forecast and trading clients, member billing, own meters.

**16. Verified, and what comes next.**

- Open from earlier milestones: deployment plus dash0, own master data, Security Board review of
  the security concept.
- Questions for the lecturers: is the AIT data product still needed, what does the Infra team's
  template expect, when do weather and noise come to the simulation.

## Questions you might get

- **"Is it deployed?"** No, on purpose: local first. The Kubernetes files are ready; we still need
  the kubeconfig and the Infra team's template.
- **"Why TypeScript instead of the Python example?"** One language for frontend and backend,
  shared types between them, and the team's experience.
- **"Did you add your own metering points?"** Not yet. Optional for now; own meters come with
  Labor 4b.
- **"How does this relate to the first prototype?"** The Python prototype was the starting
  point; this project reuses parts of it (timestamp check, OctoMesh queries). The restructure is
  being agreed in the team.

## Terms

- **D+1:** the distribution of a day runs on the following evening.
- **Registers:** G.01 consumption (or production, for producers); G.03 consumption covered by the
  community; G.01T production fed into the community; P.01T surplus.
- **EDA:** the Austrian data exchange between grid operators and energy communities; the lab
  simulates it.

# Partner simulator

Local stand-ins for the AIT forecast service (contract v1.0) and three IMC trading platforms
(contract v0.3.1), so eg-aa's forecast and trading path can be built and tested before the real
services are reachable (decision D22, `docs/architecture.pdf` section 8). Development and tests only:
it listens on `127.0.0.1`, keeps everything in memory and is never deployed.

No runtime dependencies: Node 26 runs the TypeScript files directly.

## Run

```sh
pnpm sim            # AIT :4010, platform A :4011, B :4012, C :4013
pnpm sim:fixture    # optional: export past daily totals for the AIT stand-in (needs the database)
```

| Role         | Port | Behaviour                                                                             |
| ------------ | ---- | ------------------------------------------------------------------------------------- |
| AIT stand-in | 4010 | Asynchronous forecast; same day last year from the fixture (or a seasonal model) ±5 % |
| Platform A   | 4011 | Oversupply shared in proportion to the offers (reference rule of the contract)        |
| Platform B   | 4012 | Oversupply served by price rank: no price expectation first, then the cheapest        |
| Platform C   | 4013 | Like A, but `flaky` by default: the first two attempts of every position request fail |

All three platforms apply the contract's invariants: the communities deliver `min(S, D)`, the
reserve plant covers `max(D - S, 0)`, amounts are rounded to 0.01 EUR, and the same input gives the
same result. Simulated communities `eg-sim-1` to `eg-sim-3` submit positions to every market, so
eg-aa trades against counterparties.

## Local test keys

These are test values for localhost only, also in `apps/api/.env.example`:

| Setting                        | Value               |
| ------------------------------ | ------------------- |
| AIT key of eg-aa (Bearer)      | `sim-eg-aa-ait-key` |
| IMC key of eg-aa (`X-API-Key`) | `sim-eg-aa-imc-key` |
| Admin token of the simulator   | `sim-admin-token`   |

Environment variables `SIM_*` in `src/config.ts` change ports and keys.

## Control

```sh
pnpm sim:ctl open 2026-12-11 balanced --platform A   # open a market (60 minutes by default)
pnpm sim:ctl close 2026-12-11 --platform A           # close and settle (contract admin route)
pnpm sim:ctl mode C reject                           # none | flaky | lost-answer | down | slow | reject | reserve-outage
pnpm sim:ctl ait-mode down                           # ok | down | slow | fail | absurd
pnpm sim:ctl state --platform A
```

Scenarios set the positions of the simulated communities: `balanced`, `undersupply`,
`oversupply`, `no-demand`, `no-offers`, `empty`. eg-aa's own position comes on top.

## Demo: one delivery day end to end

With the simulator running and the local `.env` pointing at it (see `apps/api/.env.example`):

```sh
pnpm sim:ctl open 2026-12-11 balanced --platform A
pnpm trading:forecast 2026-12-11      # forecast from AIT, position stored (PLANNED)
pnpm trading:run 2026-12-11           # submitted with Idempotency-Key (SUBMITTED)
pnpm sim:ctl ait-mode down
pnpm trading:forecast 2026-12-11      # fallback from own daily totals, marked; quantity changes
pnpm trading:run 2026-12-11           # correction before close (PUT)
pnpm sim:ctl ait-mode ok
pnpm sim:ctl close 2026-12-11 --platform A
pnpm trading:run 2026-12-11           # allocation and trades stored (SETTLED)
pnpm trading:forecast 2026-12-11      # refused: the position is final after close
```

The dashboard page "Forecast & trading" shows every delivery day with source, status, allocation,
trades and amount. Further cases: `mode C reject` (position REJECTED with the platform's reason),
`ait-mode absurd` (forecast implausible, fallback used), a market opened with `--minutes 0`
(closed before submission, FAILED), platform C in `flaky` mode (retries with the same key create
the position once), `mode C lost-answer` (the position is stored but the first answer is lost with
504; the retry with the same key gets the stored position). The trading job uses one platform per run: set `IMC_PLATFORM` and
`IMC_BASE_URL` (A :4011, B :4012, C :4013).

## Tests

`pnpm --filter @eg-aa/partner-sim test`: settlement against the contract's invariants and its
reference example, idempotency, one position per community and day, corrections after close, lost
answers, community binding at AIT and the asynchronous forecast. eg-aa's own IMC client is tested
against this simulator in mode `lost-answer` (`apps/api/src/trading/imc.client.spec.ts`).

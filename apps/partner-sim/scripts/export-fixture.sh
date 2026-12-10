#!/usr/bin/env bash
# Exports the community's daily consumption and production from the local database, so the AIT
# stand-in can forecast "same day last year" from real values. Community totals only (no member
# data); the file stays local (git-ignored). Usage: pnpm sim:fixture
set -euo pipefail
cd "$(dirname "$0")/../../.."
mkdir -p apps/partner-sim/data
docker compose -f deploy/compose.yaml exec -T postgres psql -U egaa -d egaa -At -F , -c "
  select day,
         round(sum(kwh) filter (where obis_code = '1-1:1.9.0 G.01'), 3),
         round(sum(kwh) filter (where obis_code = '1-1:2.9.0 G.01'), 3)
  from daily_total group by day order by day" > apps/partner-sim/data/daily-totals.csv
echo "written: apps/partner-sim/data/daily-totals.csv ($(wc -l < apps/partner-sim/data/daily-totals.csv) days)"

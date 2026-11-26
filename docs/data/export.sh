#!/usr/bin/env bash
# Regenerates the analysis data of community-report.tex from the local eg-aa database
# (PostgreSQL from deploy/compose.yaml must be running). Usage: docs/data/export.sh
set -euo pipefail

DATA_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DATA_DIR/../.." && pwd)"

docker compose -f "$ROOT/deploy/compose.yaml" exec -T postgres \
  psql -U egaa -d egaa -q -At -F , -v ON_ERROR_STOP=1 < "$DATA_DIR/export.sql" |
  awk -v dir="$DATA_DIR" '/^##FILE / { file = dir "/" $2; printf "" > file; next } file { print >> file }'

echo "written: $(cd "$DATA_DIR" && ls *.csv summary.tex | tr '\n' ' ')"

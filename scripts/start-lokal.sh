#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

python=.venv/bin/python
historie_key="$("$python" -c 'import os; from dotenv import load_dotenv; load_dotenv(".env"); print(os.getenv("EG_AIT_TAGESSUMMEN_KEY", ""))')"
if [[ -z "$historie_key" ]]; then
    printf '%s\n' 'Für den lokalen AIT-Test fehlt EG_AIT_TAGESSUMMEN_KEY in .env.' >&2
    exit 1
fi

ait_key="$("$python" -c 'import secrets; print(secrets.token_urlsafe(32))')"
imc_key="$("$python" -c 'import secrets; print(secrets.token_urlsafe(32))')"
demo_modus="$("$python" -c 'import os; from dotenv import load_dotenv; load_dotenv(".env"); print(int(not any(wert for key, wert in os.environ.items() if key.startswith("OIDC_"))))')"
docker compose -p eg-aa up -d --wait postgres importer

EG_TEST_EG_URL=http://127.0.0.1:8000 EG_TEST_EG_BEARER="Bearer $historie_key" \
    EG_TEST_AIT_BEARER="Bearer $ait_key" EG_TEST_IMC_KEY="$imc_key" \
    "$python" -m uvicorn local_partner_test:app --app-dir backend --host 127.0.0.1 --port 8001 --no-proxy-headers &
partner_pid=$!

cleanup() {
    kill "$partner_pid" "${app_pid:-$partner_pid}" 2>/dev/null || true
    wait "$partner_pid" "${app_pid:-$partner_pid}" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

EG_KUNDENLOGIN="${EG_KUNDENLOGIN:-1}" DASHBOARD_DEV_MODE="$demo_modus" EG_PARTNER_TEST=1 EG_POSTGRES_HOST=127.0.0.1 EG_POSTGRES_PORT=55432 \
    EG_AIT_TAGESSUMMEN_KEY="$historie_key" EG_AIT_API_KEY="$ait_key" EG_IMC_API_KEY="$imc_key" \
    EG_AIT_URL=http://127.0.0.1:8001/ait EG_IMC_URL=http://127.0.0.1:8001/imc \
    "$python" -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-proxy-headers &
app_pid=$!

wait -n "$partner_pid" "$app_pid"

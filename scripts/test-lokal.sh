#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

.venv/bin/python - <<'PY'
import os
from decimal import Decimal

import httpx
from dotenv import load_dotenv

load_dotenv(".env")

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=30, trust_env=False) as http:
    html = http.get("/dashboard")
    assert html.status_code == 200 and "Prognose und Handel" in html.text
    historie = "/ait/v1/tagessummen?von=2026-10-24&bis=2026-10-24&liefertag=2026-10-26"
    assert http.get(historie).status_code == 401
    daten = http.get(historie, headers={
        "Authorization": "Bearer " + os.environ["EG_AIT_TAGESSUMMEN_KEY"],
    }).raise_for_status().json()
    assert daten["dataUntil"] == "2026-10-24" and daten["days"][0]["netKwh"] == -476.265
    print("EG-Historie aus bestehender Compose-Datenbank: 401 ohne Schlüssel, 200 mit AIT-Schlüssel.")

    aktion = {"X-EG-AA-Action": "1"}
    pfad = "/dashboard/api/prognose?datum=2026-10-26"
    assert http.post(pfad).status_code == 403
    anfrage = http.post(pfad, headers=aktion)
    if anfrage.status_code != 200:
        raise RuntimeError(f"Prognoseauftrag: HTTP {anfrage.status_code} {anfrage.text}")
    assert anfrage.json()["auftrag"]["status"] in {"PENDING", "DONE"}
    ergebnis = http.get(pfad).raise_for_status().json()
    assert ergebnis["auftrag"]["status"] == "DONE"
    assert ergebnis["auftrag"]["requestId"] == anfrage.json()["auftrag"]["requestId"]
    assert ergebnis["auftrag"]["result"]["dataUntil"] == "2026-10-24"
    assert Decimal(ergebnis["auftrag"]["result"]["netKwh"]) == Decimal("-476.265")
    assert ergebnis["position"]["type"] == "DEMAND"
    print(f"AIT-Testdienst: {anfrage.json()['auftrag']['status']} → DONE · Bedarf 476,265 kWh.")

    handel = "/dashboard/api/testmarkt?datum=2026-10-26"
    assert http.post(handel).status_code == 403
    position = http.post(handel, headers=aktion).raise_for_status().json()["position"]
    wiederholung = http.post(handel, headers=aktion).raise_for_status().json()["position"]
    assert position["type"] == "DEMAND" and position["quantityKwh"] == 476.265
    assert position["status"] in {"OPEN", "PROCESSED"} and position["id"] == wiederholung["id"]
    print(f"IMC-Testdienst: Position {position['status']} bestätigt, Wiederholung liefert dieselbe ID.")
PY

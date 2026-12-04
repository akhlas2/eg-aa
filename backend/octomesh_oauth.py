"""Gemeinsame OctoMesh-Konfiguration und OAuth-Anmeldung für API und Importer."""

import logging
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

TENANT = os.environ.get("OCTO_TENANT", "")
CLIENT_ID = os.environ.get("OCTO_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("OCTO_CLIENT_SECRET", "")
TOKEN_URL = os.environ.get("OCTO_TOKEN_URL", "https://connect.machasing.com/connect/token")
ASSETS_URL = os.environ.get("OCTO_ASSETS_URL", "https://assets.machasing.com").rstrip("/")
ARCHIVE_ID = os.environ.get("ARCHIVE_ID", "ec0000000000000000000a01")

log = logging.getLogger(__name__)
_token = {"wert": "", "gueltig_bis": 0.0}


def token() -> str:
    if _token["wert"] and time.time() < _token["gueltig_bis"] - 60:
        return _token["wert"]
    antwort = httpx.post(TOKEN_URL, timeout=15, data={
        "grant_type": "client_credentials", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET,
        "scope": "octo_api", "acr_values": f"tenant:{TENANT}",
    })
    if antwort.status_code != 200:
        raise RuntimeError(f"Token-Abruf fehlgeschlagen: HTTP {antwort.status_code}")
    daten = antwort.json()
    _token.update(wert=daten["access_token"], gueltig_bis=time.time() + daten.get("expires_in", 300))
    log.info("neues Token geholt, gültig %s s", daten.get("expires_in"))
    return _token["wert"]

"""Prüft den PostgreSQL-Ausfall und Wiederanlauf mit synthetischen EG-AA-Daten."""

import argparse
import datetime as dt
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg

PROJEKT = Path(__file__).resolve().parents[1]
MANDANT = "eg-aa-ausfalltest"
TAG = dt.date(2026, 10, 23)
ABFRAGEN = {
    "/dashboard/api/importstatus": "Lokaler Importstatus nicht verfügbar",
    f"/dashboard/api/nettoverlauf?datum={TAG}": "Lokale PostgreSQL-Tagessummen nicht verfügbar",
    f"/dashboard/api/monatsprofil?datum={TAG}": "Lokale PostgreSQL-Tagessummen nicht verfügbar",
    f"/dashboard/api/tagesprofil?datum={TAG}": "Gespeicherte Viertelstundenwerte nicht verfügbar",
}


def docker(*argumente):
    return subprocess.check_output(
        ["docker", *argumente], stdin=subprocess.DEVNULL, text=True, timeout=40,
    ).strip()


def loopback_socket():
    adresse = socket.socket()
    adresse.bind(("127.0.0.1", 0))
    return adresse


def testdaten_speichern():
    from data_quality import tagesfenster
    from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
    from import_tagessummen import SCHEMA, UPSERT
    from tagessummen_db import GESAMTERZEUGUNG, IMPORTSTATUS_SCHEMA, IMPORTSTATUS_SPEICHERN
    from tagessummen_db import verbinde_tagessummen
    from viertelstunden_db import speichere_viertelstunden

    register = {GESAMTVERBRAUCH: 2, GESAMTERZEUGUNG: 1, VERBRAUCH: 1, ANGEBOT: 1, UEBERSCHUSS: 0}
    beginn, ende = tagesfenster(TAG)
    anzahl = (ende - beginn) // dt.timedelta(minutes=15)
    zeitpunkte = [beginn + dt.timedelta(minutes=15 * i) for i in range(1, anzahl + 1)]
    with verbinde_tagessummen() as db, db.cursor() as cursor:
        db.execute(SCHEMA)
        db.execute(IMPORTSTATUS_SCHEMA)
        cursor.executemany(UPSERT, [
            (MANDANT, TAG, "testpunkt", code, code, wert * anzahl, wert * anzahl, anzahl, 0, 0)
            for code, wert in register.items()
        ])
        speichere_viertelstunden(db, MANDANT, TAG, [
            ("testpunkt", code, code, dict.fromkeys(zeitpunkte, (wert, "L1")))
            for code, wert in register.items() if code != ANGEBOT
        ])
        db.execute(IMPORTSTATUS_SPEICHERN, (MANDANT, TAG, anzahl * len(register), 0))


def warte_auf_postgres():
    from tagessummen_db import verbinde_tagessummen

    bis = time.monotonic() + 30
    while time.monotonic() < bis:
        try:
            with verbinde_tagessummen():
                return
        except psycopg.OperationalError:
            time.sleep(0.5)
    raise RuntimeError("Das Test-PostgreSQL wurde nicht rechtzeitig bereit.")


def status_pruefen(client, pfad, erwartet):
    antwort = client.get(pfad)
    if antwort.status_code != erwartet:
        raise RuntimeError(f"{pfad}: HTTP {antwort.status_code}, erwartet {erwartet}.")
    return antwort


def dienst_pruefen(client):
    liveness = status_pruefen(client, "/healthz", 200).json()
    if liveness.get("status") != "ok":
        raise RuntimeError("Der Backend-Prozess meldet keinen gesunden Status.")
    status_pruefen(client, "/dashboard", 200)


def pruefe_ausfall(client, container, ansehen):
    dienst_pruefen(client)
    vorher = {pfad: status_pruefen(client, pfad, 200).json() for pfad in ABFRAGEN}
    importstatus, netto, monate, profil = vorher.values()
    if (
        importstatus.get("daten_bis") != TAG.isoformat()
        or netto["tage"][-1].get("netto_kwh") != -96
        or monate["monate"][-1].get("verbrauch_kwh") != 192
        or len(profil["intervalle"]) != 96
        or any(punkt["verbrauch_kwh"] != 2 for punkt in profil["intervalle"])
    ):
        raise RuntimeError("Die erwarteten Testmesswerte wurden vor dem Ausfall nicht gefunden.")
    print("Vor dem Ausfall · Dashboard, Prozessstatus und vier Datenabfragen: HTTP 200.", flush=True)
    if ansehen:
        input("Testdashboard öffnen und den Datenstand ansehen. Enter stoppt das Test-PostgreSQL. ")

    docker("stop", "--time", "5", container)
    dienst_pruefen(client)
    for pfad, meldung in ABFRAGEN.items():
        antwort = status_pruefen(client, pfad, 503)
        if antwort.json().get("detail") != meldung:
            raise RuntimeError(f"{pfad}: erwartete Fehlermeldung fehlt.")
    print("Während des Ausfalls · Dashboard und Prozessstatus: HTTP 200. Vier Datenabfragen: HTTP 503.", flush=True)
    if ansehen:
        input("Im Testdashboard „Übersicht aktualisieren“ klicken. Enter startet das Test-PostgreSQL. ")

    docker("start", container)
    warte_auf_postgres()
    dienst_pruefen(client)
    nachher = {pfad: status_pruefen(client, pfad, 200).json() for pfad in ABFRAGEN}
    if nachher != vorher:
        raise RuntimeError("Die API-Daten nach dem Neustart weichen vom Ausgangszustand ab.")
    print("Nach dem Neustart · Alle vier Datenabfragen: HTTP 200. Antworten unverändert.", flush=True)
    if ansehen:
        input("Erneut „Übersicht aktualisieren“ klicken. Enter beendet den Prüflauf. ")


def testbackend_pruefen(container, ansehen):
    with loopback_socket() as listener:
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--app-dir", "backend",
             "--fd", str(listener.fileno()), "--no-proxy-headers", "--no-access-log", "--log-level", "warning"],
            cwd=PROJEKT, pass_fds=(listener.fileno(),), stdin=subprocess.DEVNULL,
            env={**os.environ, "OCTO_ASSETS_URL": url, "OCTO_TOKEN_URL": f"{url}/test-ohne-octomesh"},
        )
        try:
            with httpx.Client(base_url=url, timeout=10, trust_env=False) as client:
                bis = time.monotonic() + 15
                while True:
                    try:
                        status_pruefen(client, "/healthz", 200)
                        break
                    except httpx.ConnectError:
                        if server.poll() is not None or time.monotonic() >= bis:
                            raise RuntimeError("Das separate Testbackend konnte nicht gestartet werden.") from None
                        time.sleep(0.2)
                print(f"Testdashboard · {url}/dashboard", flush=True)
                pruefe_ausfall(client, container, ansehen)
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ansehen", action="store_true", help="Pausiert für die Prüfung im Testdashboard.")
    args = parser.parse_args()
    with loopback_socket() as adresse:
        postgres_port = str(adresse.getsockname()[1])

    passwort = secrets.token_urlsafe(24)
    os.environ.update({
        "PYTHON_DOTENV_DISABLED": "1",
        "POSTGRES_PASSWORD": passwort,
        "EG_POSTGRES_PASSWORT": passwort,
        "EG_POSTGRES_HOST": "127.0.0.1",
        "EG_POSTGRES_PORT": postgres_port,
        "OCTO_TENANT": MANDANT,
        "OCTO_CLIENT_ID": "",
        "OCTO_CLIENT_SECRET": "",
        "DASHBOARD_DEV_MODE": "1",
        "EG_PARTNER_TEST": "0",
        "NO_PROXY": "127.0.0.1,localhost",
        "API_KEY": secrets.token_urlsafe(24),
    })
    container = docker(
        "run", "--pull", "never", "--detach",
        "--name", f"eg-aa-ausfall-{uuid4().hex[:12]}",
        "--publish", f"127.0.0.1:{postgres_port}:5432",
        "--env", "POSTGRES_PASSWORD", "--env", "POSTGRES_USER=eg_aa", "--env", "POSTGRES_DB=eg_aa",
        "postgres:16",
    )
    try:
        warte_auf_postgres()
        testdaten_speichern()
        testbackend_pruefen(container, args.ansehen)
    finally:
        docker("rm", "--force", "--volumes", container)
    print("Ausfallnachweis bestanden. Testbackend, Testcontainer und Testvolume entfernt.")


if __name__ == "__main__":
    main()

"""Tagessummen-Dienst: Beispiel für das Labor am 11.11.2026.

Liest die 15-Minuten-Werte einer Energiegemeinschaft über die GraphQL-API von OctoMesh
und liefert je Kalendertag die Summe pro Register. Ein Vorschlag als Startpunkt für die
Schnittstelle „Tagessummen/Tagesprofil“ an AIT, kein Vertrag.

Konfiguration nur über Umgebungsvariablen (im Cluster aus ConfigMap und Secret):

    OCTO_TENANT          Mandant, z. B. eg-lehrende
    OCTO_CLIENT_ID       Client-Credentials-Client mit Rolle StreamDataReader   (Secret)
    OCTO_CLIENT_SECRET   dessen Secret                                          (Secret)
    API_KEY              Schlüssel, den Aufrufer im Header X-API-Key mitschicken (Secret)
    OCTO_TOKEN_URL       Standard https://connect.machasing.com/connect/token
    OCTO_ASSETS_URL      Standard https://assets.machasing.com
    ARCHIVE_ID           Standard ec0000000000000000000a01 (15-Minuten-Werte)
    ZEITZONE             Standard Europe/Vienna; legt fest, wann ein Tag beginnt
"""
import datetime as dt
import json
import logging
import os
import secrets
import socket
import time
from functools import partial
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
import psycopg
from ait_tagessummen import router as ait_router
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from auth import authentifiziere_benutzer, authentifiziere_service
from grundabrechnung import KundeNichtGefunden, lade_grundabrechnung, octomesh_abfrage
from tagessummen_db import lade_importstatus, lade_monatsprofil, lade_nettoverlauf
from permissions import Benutzer, darf_gesamtuebersicht_sehen, darf_zaehlpunkt_sehen
from partner import handelsposition, prognose, sende_testposition

from pathlib import Path
from dotenv import load_dotenv

# .env automatisch aus dem Projektverzeichnis laden
load_dotenv(Path(__file__).resolve().parent.parent / ".env")



VERSION = os.environ.get("APP_VERSION", "1.0")
POD = socket.gethostname()

TENANT = os.environ.get("OCTO_TENANT", "")
CLIENT_ID = os.environ.get("OCTO_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("OCTO_CLIENT_SECRET", "")
API_KEY = os.environ.get("API_KEY", "")
TOKEN_URL = os.environ.get("OCTO_TOKEN_URL", "https://connect.machasing.com/connect/token")
ASSETS_URL = os.environ.get("OCTO_ASSETS_URL", "https://assets.machasing.com").rstrip("/")
ARCHIVE_ID = os.environ.get("ARCHIVE_ID", "ec0000000000000000000a01")
ZEITZONE = ZoneInfo(os.environ.get("ZEITZONE", "Europe/Vienna"))
MAX_TAGE = 31

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tagessummen")

app = FastAPI(title="Tagessummen", version=VERSION)
app.include_router(ait_router)

# Das Token liegt nur im Arbeitsspeicher dieses Pods und wird nie ausgegeben.
_token = {"wert": "", "gueltig_bis": 0.0}


def token() -> str:
    if _token["wert"] and time.time() < _token["gueltig_bis"] - 60:
        return _token["wert"]
    r = httpx.post(TOKEN_URL, timeout=15, data={
        "grant_type": "client_credentials", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET,
        "scope": "octo_api", "acr_values": f"tenant:{TENANT}"})
    if r.status_code != 200:
        raise RuntimeError(f"Token-Abruf fehlgeschlagen: HTTP {r.status_code}")
    d = r.json()
    _token.update(wert=d["access_token"], gueltig_bis=time.time() + d.get("expires_in", 300))
    log.info("neues Token geholt, gültig %s s", d.get("expires_in"))
    return _token["wert"]


QUERY = """
query($a: OctoObjectId!, $from: DateTime, $to: DateTime) { streamData { transientStreamDataQuery {
  groupingAggregation(archiveRtId: $a, groupByColumnPaths: ["ObisCode"], columnPaths: [
    { attributePath: "Amount.Value", aggregationType: SUM },
    { attributePath: "Amount.Value", aggregationType: COUNT }],
    arg: { from: $from, to: $to, queryMode: DEFAULT }, first: 1) {
    items { rows(first: 100) { items { cells(first: 10) { items { attributePath value } } } } } } } } }
"""


def tagesgrenzen(tag: dt.date) -> tuple[dt.datetime, dt.datetime]:
    """Beginn und Ende eines Kalendertags in der eingestellten Zeitzone, als UTC."""
    # Übungsfehler: Das Image 1.1-fehler rechnet absichtlich in UTC-Tagen (für Rollback-Übung).
    zone = dt.timezone.utc if VERSION.endswith("-fehler") else ZEITZONE
    beginn = dt.datetime.combine(tag, dt.time(), zone)
    ende = dt.datetime.combine(tag + dt.timedelta(days=1), dt.time(), zone)
    return beginn.astimezone(dt.timezone.utc), ende.astimezone(dt.timezone.utc)


def summen_eines_tags(tag: dt.date) -> dict:
    von, bis = tagesgrenzen(tag)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    r = httpx.post(f"{ASSETS_URL}/tenants/{TENANT}/GraphQL", timeout=30,
                   headers={"Authorization": f"Bearer {token()}"},
                   json={"query": QUERY, "variables": {"a": ARCHIVE_ID, "from": von.strftime(fmt), "to": bis.strftime(fmt)}})
    r.raise_for_status()
    d = r.json()
    # GraphQL meldet Fehler mit HTTP 200 im Feld "errors".
    if d.get("errors"):
        raise RuntimeError("GraphQL: " + d["errors"][0].get("message", "unbekannter Fehler"))
    register = {}
    for item in d["data"]["streamData"]["transientStreamDataQuery"]["groupingAggregation"]["items"]:
        for row in item["rows"]["items"]:
            c = {x["attributePath"]: x["value"] for x in row["cells"]["items"]}
            register[c["ObisCode"]] = {"kwh": round(float(c["amountvalue_sum"] or 0), 3),
                                       "anzahl_werte": int(c["amountvalue_count"] or 0)}
    return {"datum": tag.isoformat(), "viertelstunden": int((bis - von).total_seconds() // 900), "register": register}


def pruefe_schluessel(x_api_key: str | None):
    if not API_KEY or not x_api_key or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="X-API-Key fehlt oder ist falsch")


@app.get("/tagessummen")
def tagessummen(response: Response,
                von: dt.date = Query(description="erster Tag, z. B. 2026-10-24"),
                bis: dt.date = Query(description="letzter Tag (inklusive)"),
                x_api_key: str | None = Header(default=None)):
    pruefe_schluessel(x_api_key)
    if bis < von or (bis - von).days >= MAX_TAGE:
        raise HTTPException(status_code=400, detail=f"Zeitraum: von <= bis, höchstens {MAX_TAGE} Tage")
    response.headers["X-Pod"] = POD
    try:
        tage = [summen_eines_tags(von + dt.timedelta(days=i)) for i in range((bis - von).days + 1)]
    except (httpx.HTTPError, RuntimeError) as e:
        log.error("OctoMesh-Abfrage fehlgeschlagen: %s", e)
        raise HTTPException(status_code=502, detail="OctoMesh nicht erreichbar oder Abfrage abgelehnt")
    log.info("tagessummen %s..%s, %d Tage", von, bis, len(tage))
    return {"mandant": TENANT, "zeitzone": str(ZEITZONE), "version": VERSION, "tage": tage}


@app.get("/healthz")
def healthz():
    """Liveness: Der Prozess antwortet."""
    return {"status": "ok", "pod": POD, "version": VERSION}


@app.get("/readyz")
def readyz():
    """Readiness: Konfiguration vollständig und ein Token von OctoMesh zu bekommen."""
    fehlt = [n for n, v in [("OCTO_TENANT", TENANT), ("OCTO_CLIENT_ID", CLIENT_ID),
                            ("OCTO_CLIENT_SECRET", CLIENT_SECRET), ("API_KEY", API_KEY)] if not v]
    if fehlt:
        raise HTTPException(status_code=503, detail="fehlt: " + ", ".join(fehlt))
    try:
        token()
    except (httpx.HTTPError, RuntimeError) as e:
        raise HTTPException(status_code=503, detail=str(e))
    return {"status": "bereit", "pod": POD}


from data_quality import pruefe_vollstaendigkeit


@app.get("/datenqualitaet/test")
def datenqualitaet_test(
    datum: dt.date,
    anzahl_werte: int
):
    """Prüft testweise die Vollständigkeit von Viertelstundenwerten."""
    return pruefe_vollstaendigkeit(datum, anzahl_werte)




from tagessummen_client import lade_tagessummen
from tagesbilanz import berechne_tagesbilanz


@app.get("/eg/tagessummen")
def eg_tagessummen(
    datum: dt.date,
    x_api_key: str | None = Header(default=None)
):
    """Lädt die Tagessummen unserer Energiegemeinschaft."""

    # Zugriff nur mit gültigem API-Key erlauben
    pruefe_schluessel(x_api_key)

    try:
        return lade_tagessummen(datum)

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Tagessummen-Dienst nicht erreichbar"
        )


@app.get("/eg/tagesbilanz")
def eg_tagesbilanz(
    datum: dt.date,
    x_api_key: str | None = Header(default=None)
):
    """Berechnet die Ist-Tagesbilanz nur bei vollständigen Messdaten."""

    # 1. Zugriff prüfen
    pruefe_schluessel(x_api_key)

    # 2. Datenqualität aller Messdaten-Anker überprüfen
    try:
        qualitaet = pruefe_eg_datenqualitaet(datum)
    except Exception as fehler:
        raise HTTPException(
            status_code=502,
            detail="Datenqualitätsprüfung fehlgeschlagen"
        ) from fehler

    return bilanz_mit_qualitaet(datum, qualitaet)


def bilanz_mit_qualitaet(datum: dt.date, qualitaet: dict, tagessummen_laden=None):
    zusammenfassung = qualitaet["zusammenfassung"]

    if (
        qualitaet["anzahl_anker"] == 0
        or zusammenfassung["unvollstaendig"] > 0
        or zusammenfassung["fehler"] > 0
    ):
        raise HTTPException(
            status_code=422,
            detail={
                "meldung": "Tagesbilanz nicht freigegeben: Messdaten unvollständig",
                "datenqualitaet": zusammenfassung
            }
        )

    # 3. Tagessummen abrufen und Tagesbilanz berechnen
    try:
        abruf = tagessummen_laden or lade_tagessummen
        tagessummen = abruf(datum)
        bilanz = berechne_tagesbilanz(tagessummen)

    except (httpx.HTTPError, RuntimeError) as fehler:
        raise HTTPException(
            status_code=502,
            detail="Tagessummen-Dienst nicht erreichbar"
        ) from fehler

    except ValueError as fehler:
        raise HTTPException(
            status_code=422,
            detail=str(fehler)
        ) from fehler

    # 4. Ergebnis um die Qualitätsinformation erweitern
    bilanz["datenqualitaet"] = {
        "zeitstempel_vollstaendig": True,
        "anzahl_anker": qualitaet["anzahl_anker"],
        "vollstaendige_anker": zusammenfassung["vollstaendig"]
    }

    return bilanz




from octomesh_client import lade_messdaten_anker, lade_zeitstempel
from data_quality import pruefe_zeitstempel


@app.get("/eg/datenqualitaet")
def eg_datenqualitaet(
    datum: dt.date,
    anker_id: str,
    x_api_key: str | None = Header(default=None)
):
    """Prüft die Datenqualität eines Messdaten-Ankers."""

    pruefe_schluessel(x_api_key)
    return qualitaet_eines_ankers(datum, anker_id)


def qualitaet_eines_ankers(datum: dt.date, anker_id: str):

    try:
        zeitstempel = lade_zeitstempel(datum, anker_id)
        ergebnis = pruefe_zeitstempel(datum, zeitstempel)

        return {
            "mandant": TENANT,
            "anker_id": anker_id,
            "datenqualitaet": ergebnis
        }

    except (httpx.HTTPError, RuntimeError):
        raise HTTPException(
            status_code=502,
            detail="OctoMesh-Daten konnten nicht geladen werden"
        )



from eg_data_quality import pruefe_eg_datenqualitaet, pruefe_eg_zeitraumtag


@app.get("/eg/datenqualitaet/gesamt")
def eg_datenqualitaet_gesamt(
    datum: dt.date,
    service_id: str = Depends(authentifiziere_service),
):
    """Prüft die Datenqualität aller EG-Messdaten-Anker."""
    return gesamtqualitaet(datum)


def gesamtqualitaet(datum: dt.date):

    try:
        ergebnis = pruefe_eg_datenqualitaet(datum)

        return {
            "mandant": TENANT,
            **ergebnis,
        }

    except (httpx.HTTPError, RuntimeError):
        raise HTTPException(
            status_code=502,
            detail="OctoMesh-Daten konnten nicht geladen werden",
        )




from pathlib import Path
from fastapi.responses import FileResponse, StreamingResponse


def benutzer_der_eg(
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
) -> Benutzer:
    if benutzer is None:
        raise HTTPException(status_code=401, detail="Benutzeranmeldung erforderlich")
    if not TENANT or benutzer.mandant != TENANT or not benutzer.benutzer_id:
        log.warning("Benutzerzugriff abgewiesen: Mandant oder Identität ungültig")
        raise HTTPException(status_code=403, detail="Zugriff verweigert")
    return benutzer


def pruefe_gesamtzugriff(benutzer: Benutzer):
    if not darf_gesamtuebersicht_sehen(benutzer):
        log.warning("Benutzerzugriff auf Gesamtübersicht abgewiesen")
        raise HTTPException(status_code=403, detail="Zugriff verweigert")


@app.get("/eg/benutzer/datenqualitaet/gesamt")
def benutzer_gesamtqualitaet(
    datum: dt.date, benutzer: Benutzer = Depends(benutzer_der_eg)
):
    pruefe_gesamtzugriff(benutzer)
    return gesamtqualitaet(datum)


@app.get("/eg/benutzer/datenqualitaet")
def benutzer_ankerqualitaet(
    datum: dt.date, anker_id: str, benutzer: Benutzer = Depends(benutzer_der_eg)
):
    # Die Berechtigung gilt für die Parent-rtId im eigenen OctoMesh-Mandanten.
    try:
        anker = [a for a in lade_messdaten_anker() if a["rtId"] == anker_id]
        if len(anker) > 1:
            raise ValueError("Mehrdeutige Anker-ID")
        if not anker:
            log.warning("Benutzerzugriff auf Ankerqualität abgewiesen")
            raise HTTPException(status_code=403, detail="Zugriff verweigert")
        (parent,) = anker[0]["parent"]["items"]
        zaehlpunkt_id = parent["rtId"]
        if not isinstance(zaehlpunkt_id, str) or not zaehlpunkt_id:
            raise ValueError("Ungültige Zählpunkt-ID")
    except (httpx.HTTPError, RuntimeError, KeyError, TypeError, ValueError) as fehler:
        raise HTTPException(status_code=502, detail="Zählpunktzuordnung fehlgeschlagen") from fehler

    if not darf_zaehlpunkt_sehen(benutzer, zaehlpunkt_id):
        log.warning("Benutzerzugriff auf Ankerqualität abgewiesen")
        raise HTTPException(status_code=403, detail="Zugriff verweigert")
    return qualitaet_eines_ankers(datum, anker_id)



@app.get("/dashboard", include_in_schema=False)
def dashboard():
    """Liefert zunächst nur die Demo-Oberfläche."""

    html_datei = (
        Path(__file__).resolve().parent.parent
        / "frontend"
        / "index.html"
    )

    return FileResponse(html_datei)





# --------------------------------------------------
# Dashboard-Daten
# --------------------------------------------------

from fastapi import Request


def pruefe_dashboard_zugriff(
    request: Request,
    benutzer: Benutzer | None,
):
    """Gesamtübersicht für EG-Admins oder explizite lokale Entwicklung."""
    if benutzer is not None:
        pruefe_gesamtzugriff(benutzer_der_eg(benutzer))
    elif (
        os.environ.get("DASHBOARD_DEV_MODE") == "1"
        and request.client is not None
        and request.client.host in ("127.0.0.1", "::1")
        and request.url.hostname in ("localhost", "127.0.0.1", "::1")
        and "authorization" not in request.headers
        and "x-api-key" not in request.headers
    ):
        pruefe_schluessel(API_KEY)
    else:
        raise HTTPException(
            status_code=404,
            detail="Nicht verfügbar",
        )


def datenqualitaet_zeitraum_stream(von: dt.date, bis: dt.date):
    """Liefert je abgeschlossenem Prüftag eine JSON-Zeile."""
    datum = von
    try:
        anker_ids = [reihe["rtId"] for reihe in lade_messdaten_anker()]
        if not anker_ids or len(set(anker_ids)) != len(anker_ids):
            raise ValueError("Keine eindeutigen Messreihen für den Mandanten")
        url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
        with httpx.Client(timeout=30) as client:
            abfrage = partial(octomesh_abfrage, client, url)
            for offset in range((bis - von).days + 1):
                datum = von + dt.timedelta(days=offset)
                client.headers["Authorization"] = f"Bearer {token()}"
                ergebnis = pruefe_eg_zeitraumtag(abfrage, ARCHIVE_ID, anker_ids, datum)
                yield json.dumps(ergebnis) + "\n"
    except (httpx.HTTPError, RuntimeError, ValueError, KeyError, TypeError) as fehler:
        log.warning("Datenqualitätsprüfung für %s fehlgeschlagen (%s)", datum, type(fehler).__name__)
        yield json.dumps({"datum": datum.isoformat(), "fehler": "OctoMesh-Prüfung wurde unterbrochen."}) + "\n"


@app.get("/dashboard/api/datenqualitaet/zeitraum", include_in_schema=False)
def dashboard_datenqualitaet_zeitraum(
    request: Request,
    von: dt.date,
    bis: dt.date,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if von > bis or bis == dt.date.max:
        raise HTTPException(status_code=422, detail="Ungültiger Zeitraum. Der Endtag muss am oder nach dem Starttag liegen.")
    return StreamingResponse(
        datenqualitaet_zeitraum_stream(von, bis),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.post("/dashboard/api/prognose", tags=["EG-AA · Prognose und Handel"])
@app.get("/dashboard/api/prognose", tags=["EG-AA · Prognose und Handel"])
def dashboard_prognose(
    request: Request, datum: dt.date,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if request.method == "POST" and request.headers.get("X-EG-AA-Action") != "1":
        raise HTTPException(403, "Aktion muss ausdrücklich bestätigt werden")
    if not TENANT:
        raise HTTPException(503, "EG-Mandant ist nicht konfiguriert")
    try:
        auftrag = prognose(TENANT, datum, anfragen=request.method == "POST")
        return {
            "auftrag": auftrag,
            "position": handelsposition(auftrag) if auftrag.status == "DONE" else None,
            "lokaler_testmarkt": os.getenv("EG_PARTNER_TEST") == "1",
        }
    except (httpx.HTTPError, ValueError, TypeError, KeyError, ArithmeticError) as fehler:
        raise HTTPException(502, "Prognosedienst nicht erreichbar oder Antwort ungültig") from fehler


@app.post("/dashboard/api/testmarkt", tags=["EG-AA · Prognose und Handel"])
def dashboard_testmarkt(
    request: Request, datum: dt.date,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if request.headers.get("X-EG-AA-Action") != "1":
        raise HTTPException(403, "Aktion muss ausdrücklich bestätigt werden")
    if os.getenv("EG_PARTNER_TEST") != "1":
        raise HTTPException(403, "Positionsversand ist nur für den lokalen Testmarkt freigegeben")
    try:
        auftrag = prognose(TENANT, datum, anfragen=False)
        return {"position": sende_testposition(auftrag)}
    except (httpx.HTTPError, ValueError, TypeError, KeyError, ArithmeticError) as fehler:
        raise HTTPException(502, "Testmarkt nicht erreichbar oder Antwort ungültig") from fehler


@app.get("/dashboard/api/importstatus", include_in_schema=False)
def dashboard_importstatus(
    request: Request,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    try:
        return lade_importstatus(TENANT)
    except (RuntimeError, psycopg.Error) as fehler:
        raise HTTPException(status_code=503, detail="Lokaler Importstatus nicht verfügbar") from fehler


@app.get("/dashboard/api/monatsprofil", include_in_schema=False)
def dashboard_monatsprofil(
    request: Request,
    datum: dt.date,
    zeitraum: Literal["30", "90", "365", "alle"] | None = None,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if zeitraum not in (None, "alle") and datum.toordinal() < int(zeitraum):
        raise HTTPException(status_code=422, detail="Liefertag außerhalb des darstellbaren Zeitraums")
    try:
        return lade_monatsprofil(TENANT, datum, zeitraum)
    except (RuntimeError, psycopg.Error) as fehler:
        raise HTTPException(status_code=503, detail="Lokale PostgreSQL-Tagessummen nicht verfügbar") from fehler


@app.get("/dashboard/api/nettoverlauf", include_in_schema=False)
def dashboard_nettoverlauf(
    request: Request,
    datum: dt.date,
    zeitraum: Literal["30", "90", "365", "alle"] = "30",
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    tage = None if zeitraum == "alle" else int(zeitraum)
    if tage is not None and datum.toordinal() < tage:
        raise HTTPException(status_code=422, detail="Liefertag außerhalb des darstellbaren Zeitraums")
    try:
        return lade_nettoverlauf(TENANT, datum, tage)
    except (RuntimeError, psycopg.Error) as fehler:
        raise HTTPException(status_code=503, detail="Lokale PostgreSQL-Tagessummen nicht verfügbar") from fehler


@app.get("/dashboard/api/grundabrechnung", include_in_schema=False)
def dashboard_grundabrechnung(
    request: Request,
    datum: dt.date,
    kundennummer: str | None = Query(default=None, min_length=1, max_length=128),
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if not TENANT or not CLIENT_ID or not CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="OctoMesh ist nicht konfiguriert")
    if datum == dt.date.max or (kundennummer is not None and datum < dt.date.min + dt.timedelta(days=29)):
        raise HTTPException(status_code=422, detail="Liefertag außerhalb des darstellbaren Zeitraums")
    try:
        url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
        if kundennummer is None:
            return lade_grundabrechnung(datum, url, token(), ARCHIVE_ID)
        return lade_grundabrechnung(datum, url, token(), ARCHIVE_ID, kundennummer)
    except KundeNichtGefunden as fehler:
        raise HTTPException(status_code=404, detail=str(fehler)) from fehler
    except (httpx.HTTPError, RuntimeError, KeyError, TypeError, ValueError, ArithmeticError) as fehler:
        raise HTTPException(
            status_code=502, detail="Abrechnungsdaten konnten nicht vollständig geprüft werden"
        ) from fehler


@app.get("/dashboard/api/uebersicht", include_in_schema=False)
def dashboard_uebersicht(
    request: Request,
    datum: dt.date,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    qualitaet = gesamtqualitaet(datum)
    bilanzfehler = None
    try:
        bilanz = bilanz_mit_qualitaet(datum, qualitaet, lade_dashboard_tagessummen)
    except HTTPException as fehler:
        if fehler.status_code not in (422, 502):
            raise
        bilanz = None
        bilanzfehler = (
            "Messdaten unvollständig oder ungültig."
            if fehler.status_code == 422
            else "Tagessummen konnten nicht aus OctoMesh geladen werden."
        )

    return {
        "mandant": TENANT,
        "datum": datum.isoformat(),
        "tagesbilanz": bilanz,
        "bilanzfehler": bilanzfehler,
        "datenqualitaet": qualitaet,
    }


def lade_dashboard_tagessummen(datum: dt.date) -> dict:
    """Aggregiert die Tagessummen direkt im OctoMesh-Mandanten."""
    return {"mandant": TENANT, "tage": [summen_eines_tags(datum)]}

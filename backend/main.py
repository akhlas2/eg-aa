"""Backend der Energiegemeinschaft EG-AA mit Dashboard, Daten- und Partner-APIs.

Konfiguration nur über Umgebungsvariablen (im Cluster aus ConfigMap und Secret):

    OCTO_TENANT          Mandant, z. B. eg-aa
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
import socket
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
import psycopg
from ait_tagessummen import router as ait_router
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from starlette.datastructures import MutableHeaders
from auth import authentifiziere_benutzer as authentifiziere_bearer
from auth import authentifiziere_service
from dashboard_liefertag import beobachtete_rohmengen, quellenstatus, termine
from dashboard_demo import (
    DEMO_COOKIE, dashboard_loopback, demo_benutzer, demo_rolle, demo_zaehlpunkt,
    lokales_dashboard, setze_demo_sitzung,
)
from grundabrechnung import STAMMDATEN, KundeNichtGefunden, lade_grundabrechnung, octomesh_abfrage
from import_tagessummen import IMPORT_FEHLER, importiere_viertelstunden, lade_tag
from kunden_lokal import router as kunden_router
from kundenverwaltung import router as verwaltung_router
from marktabrechnung import Marktseite, marktabrechnung_mit_beispielwerten
from octomesh_oauth import ARCHIVE_ID, ASSETS_URL, CLIENT_ID, CLIENT_SECRET, TENANT, token
from tagessummen_db import (
    lade_importlaeufe,
    lade_importstatus,
    lade_tagesimport,
    lade_monatsprofil,
    lade_nettoverlauf,
    lade_ist_vergleich,
)
from permissions import Benutzer, Rolle, darf_gesamtuebersicht_sehen, darf_zaehlpunkt_sehen
from partner import handelsposition, lade_imc_tagesabschluss, prognose, schliesse_lokalen_testmarkt, sende_testposition
from referenzhandel import abgleich as referenz_abgleich, mitgliederabschluss, router as referenz_router
from portal_oidc import CallbackOhneParameter, portal_benutzer, router as portal_router
from viertelstunden_db import PilotabgleichFehlgeschlagen, lade_tagesprofil

VERSION = os.environ.get("APP_VERSION", "1.0")
POD = socket.gethostname()

API_KEY = os.environ.get("API_KEY", "")
ZEITZONE = ZoneInfo(os.environ.get("ZEITZONE", "Europe/Vienna"))
MAX_TAGE = 31

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tagessummen")
logging.getLogger("uvicorn.access").addFilter(CallbackOhneParameter())

app = FastAPI(
    title="EG-AA API",
    version=VERSION,
    description="Energiedaten, Datenqualität und Partner-Schnittstellen der Energiegemeinschaft EG-AA.",
    openapi_tags=[
        {"name": "Betrieb", "description": "Prozessstatus und OctoMesh-Bereitschaft."},
        {"name": "EG-AA · Energiedaten", "description": "Messdaten und Auswertungen für technische Clients."},
        {"name": "EG-AA · Benutzerzugriff", "description": "Datenqualität mit persönlichem Token und Rollenprüfung."},
        {"name": "AIT · EG-AA", "description": "Historische Tageswerte für den AIT-Prognosedienst."},
        {"name": "EG-AA · Prognose und Handel", "description": "Prognoseauftrag, Ergebnis und separater Positionsversand."},
    ],
)


class BrowserSchutz:
    """Nur die Header bearbeiten, damit der NDJSON-Stream ungepuffert bleibt."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def antwort(nachricht):
            if nachricht["type"] == "http.response.start":
                header = MutableHeaders(scope=nachricht)
                header["X-Content-Type-Options"] = "nosniff"
                header["Referrer-Policy"] = "no-referrer"
                header["Cache-Control"] = "no-store"
                typ = header.get("content-type", "").split(";")[0]
                if typ in {"application/json", "application/x-ndjson"}:
                    header["Content-Security-Policy"] = "default-src 'none'; sandbox; frame-ancestors 'none'"
                elif scope["path"] == "/dashboard" and typ == "text/html":
                    header["Content-Security-Policy"] = "base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
            await send(nachricht)

        await self.app(scope, receive, antwort)


app.add_middleware(BrowserSchutz)
app.include_router(ait_router)
app.include_router(portal_router)
app.include_router(kunden_router)
app.include_router(verwaltung_router)
app.include_router(referenz_router)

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


def tagessummen_daten(von: dt.date, bis: dt.date) -> dict:
    tage = [summen_eines_tags(von + dt.timedelta(days=i)) for i in range((bis - von).days + 1)]
    return {"mandant": TENANT, "zeitzone": str(ZEITZONE), "version": VERSION, "tage": tage}


def tagessummen_antwort(response: Response, von: dt.date, bis: dt.date) -> dict:
    if bis < von or (bis - von).days >= MAX_TAGE:
        raise HTTPException(status_code=400, detail=f"Zeitraum: von <= bis, höchstens {MAX_TAGE} Tage")
    if von == dt.date.min or bis == dt.date.max:
        raise HTTPException(status_code=400, detail="Datumsgrenze für den Wiener Liefertag überschritten")
    response.headers["X-Pod"] = POD
    try:
        daten = tagessummen_daten(von, bis)
    except (httpx.HTTPError, RuntimeError) as fehler:
        log.error("OctoMesh-Abfrage für Tagessummen fehlgeschlagen")
        raise HTTPException(
            status_code=502,
            detail="Tagessummen konnten nicht aus OctoMesh geladen werden.",
        ) from fehler
    log.info("tagessummen %s..%s, %d Tage", von, bis, len(daten["tage"]))
    return daten


@app.get("/tagessummen", include_in_schema=False, dependencies=[Depends(authentifiziere_service)])
def tagessummen(response: Response, von: dt.date, bis: dt.date):
    """Kompatibilitätsroute für frühere Clients mit einem Datumsbereich."""
    return tagessummen_antwort(response, von, bis)


@app.get("/healthz", tags=["Betrieb"], summary="Prozessstatus prüfen")
def healthz():
    """Liveness: Der Prozess antwortet."""
    return {"status": "ok"}


@app.get("/readyz", tags=["Betrieb"], summary="OctoMesh-Bereitschaft prüfen")
def readyz():
    """Readiness: Konfiguration vollständig und ein Token von OctoMesh zu bekommen."""
    fehlt = [n for n, v in [("OCTO_TENANT", TENANT), ("OCTO_CLIENT_ID", CLIENT_ID),
                            ("OCTO_CLIENT_SECRET", CLIENT_SECRET), ("API_KEY", API_KEY)] if not v]
    if fehlt:
        raise HTTPException(status_code=503, detail="Konfiguration unvollständig")
    try:
        token()
    except (httpx.HTTPError, RuntimeError):
        raise HTTPException(status_code=503, detail="OctoMesh derzeit nicht verfügbar") from None
    return {"status": "bereit"}


from data_quality import pruefe_vollstaendigkeit


@app.get("/datenqualitaet/test", include_in_schema=False)
def datenqualitaet_test(
    datum: dt.date,
    anzahl_werte: int
):
    """Prüft testweise die Vollständigkeit von Viertelstundenwerten."""
    return pruefe_vollstaendigkeit(datum, anzahl_werte)




from tagesbilanz import berechne_tagesbilanz, pruefe_verteilung


@app.get(
    "/eg/tagessummen",
    tags=["EG-AA · Energiedaten"],
    summary="Tagessummen für einen Tag oder Zeitraum abrufen",
    dependencies=[Depends(authentifiziere_service)],
)
def eg_tagessummen(
    response: Response,
    datum: dt.date | None = Query(default=None, description="Ein einzelner Wiener Liefertag."),
    von: dt.date | None = Query(default=None, description="Erster Tag des Zeitraums."),
    bis: dt.date | None = Query(default=None, description="Letzter Tag des Zeitraums, einschließlich."),
):
    """Lädt kWh und Anzahl der Viertelstundenwerte je Register direkt aus OctoMesh.

    Verwende entweder `datum` oder `von` und `bis` für bis zu 31 Tage.
    """
    if datum is not None and von is None and bis is None:
        return tagessummen_antwort(response, datum, datum)
    if datum is None and von is not None and bis is not None:
        return tagessummen_antwort(response, von, bis)
    raise HTTPException(status_code=422, detail="Entweder datum oder von und bis angeben")


@app.get(
    "/eg/tagesbilanz",
    tags=["EG-AA · Energiedaten"],
    summary="Ist-Tagesbilanz mit Datenqualitätsprüfung abrufen",
    dependencies=[Depends(authentifiziere_service)],
)
def eg_tagesbilanz(datum: dt.date):
    """Berechnet die Ist-Tagesbilanz nur bei vollständigen Messdaten."""

    try:
        qualitaet = pruefe_eg_datenqualitaet(datum)
    except Exception as fehler:
        raise HTTPException(
            status_code=502,
            detail="Datenqualitätsprüfung fehlgeschlagen"
        ) from fehler

    return bilanz_mit_qualitaet(datum, qualitaet)


def bilanz_mit_qualitaet(datum: dt.date, qualitaet: dict, datensaetze=None):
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
        if "zaehlpunkte" in qualitaet:
            register = {}
            reihen = lade_tag(datum) if datensaetze is None else datensaetze
            for _, _, _, code, _, kwh, _, anzahl, fehlend, _ in reihen:
                if kwh is None or fehlend:
                    raise ValueError("Erwartete Messwerte fehlen")
                summe = register.setdefault(code, {"kwh": Decimal(0), "anzahl_werte": 0})
                summe["kwh"] += kwh
                summe["anzahl_werte"] += anzahl
            tagessummen = {"mandant": TENANT, "tage": [
                {"datum": datum.isoformat(), "register": register},
            ]}
        else:
            tagessummen = tagessummen_daten(datum, datum)
        bilanz = berechne_tagesbilanz(tagessummen)

    except (httpx.HTTPError, RuntimeError) as fehler:
        raise HTTPException(
            status_code=502,
            detail="Tagessummen konnten nicht aus OctoMesh geladen werden."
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
        "vollstaendige_anker": zusammenfassung["vollstaendig"],
        "verteilungsabgleich": pruefe_verteilung(tagessummen["tage"][0]["register"]),
    }

    return bilanz




from octomesh_client import lade_messdaten_anker, lade_zeitstempel
from data_quality import pruefe_zeitstempel


class MessreihenAbfrage(BaseModel):
    datum: dt.date
    anker_id: str = Field(min_length=1)


@app.post(
    "/eg/datenqualitaet",
    tags=["EG-AA · Energiedaten"],
    summary="Datenqualität einer Messreihe prüfen",
    dependencies=[Depends(authentifiziere_service)],
)
def eg_datenqualitaet(abfrage: MessreihenAbfrage, response: Response):
    """Prüft die Datenqualität eines Messdaten-Ankers."""

    ergebnis = qualitaet_eines_ankers(abfrage.datum, abfrage.anker_id)
    response.headers["Cache-Control"] = "no-store"
    return ergebnis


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



from eg_data_quality import pruefe_eg_datenqualitaet, pruefe_stammdaten_tag


@app.get(
    "/eg/datenqualitaet/gesamt",
    tags=["EG-AA · Energiedaten"],
    summary="Datenqualität aller EG-Messreihen prüfen",
    dependencies=[Depends(authentifiziere_service)],
)
def eg_datenqualitaet_gesamt(datum: dt.date):
    """Prüft die Datenqualität aller EG-Messdaten-Anker."""
    return gesamtqualitaet(datum)


def gesamtqualitaet(datum: dt.date):

    try:
        ergebnis = pruefe_eg_datenqualitaet(datum)

        return {
            "mandant": TENANT,
            **ergebnis,
        }

    except (httpx.HTTPError, RuntimeError, ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=502,
            detail="OctoMesh-Daten konnten nicht geladen werden",
        )




from pathlib import Path
from fastapi.responses import FileResponse, StreamingResponse


def authentifiziere_benutzer(
    request: Request, bearer_benutzer: Benutzer | None = Depends(authentifiziere_bearer)
) -> Benutzer | None:
    if "authorization" in request.headers or "x-api-key" in request.headers:
        return bearer_benutzer
    return portal_benutzer(request)


def benutzer_der_eg(
    request: Request,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
) -> Benutzer:
    if benutzer is None:
        benutzer = demo_benutzer(request, TENANT)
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


@app.get(
    "/eg/benutzer/datenqualitaet/gesamt",
    tags=["EG-AA · Benutzerzugriff"],
    summary="Datenqualität der Gemeinschaft als Admin prüfen",
)
def benutzer_gesamtqualitaet(
    datum: dt.date, benutzer: Benutzer = Depends(benutzer_der_eg)
):
    pruefe_gesamtzugriff(benutzer)
    return gesamtqualitaet(datum)


@app.post(
    "/eg/benutzer/datenqualitaet",
    tags=["EG-AA · Benutzerzugriff"],
    summary="Datenqualität einer berechtigten Messreihe prüfen",
)
def benutzer_ankerqualitaet(
    abfrage: MessreihenAbfrage, response: Response, benutzer: Benutzer = Depends(benutzer_der_eg)
):
    # Die Berechtigung gilt für die Parent-rtId im eigenen OctoMesh-Mandanten.
    anker_id = abfrage.anker_id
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
    ergebnis = qualitaet_eines_ankers(abfrage.datum, anker_id)
    response.headers["Cache-Control"] = "no-store"
    return ergebnis



@app.get("/dashboard", include_in_schema=False)
def dashboard():
    """Liefert die Dashboard-Oberfläche ohne geschützte Daten."""

    html_datei = (
        Path(__file__).resolve().parent.parent
        / "frontend"
        / "index.html"
    )

    return FileResponse(html_datei)





# --------------------------------------------------
# Dashboard-Daten
# --------------------------------------------------

def pruefe_dashboard_zugriff(
    request: Request,
    benutzer: Benutzer | None,
):
    """Gesamtübersicht für EG-Admins oder explizite lokale Entwicklung."""
    lokal = lokales_dashboard(request)
    if benutzer is not None or (lokal and DEMO_COOKIE in request.cookies):
        pruefe_gesamtzugriff(benutzer_der_eg(request, benutzer))
    elif lokal:
        if not API_KEY:
            raise HTTPException(status_code=401, detail="X-API-Key fehlt oder ist falsch")
    else:
        raise HTTPException(
            status_code=404,
            detail="Nicht verfügbar",
        )


def pruefe_dashboard_demo(request: Request):
    if not lokales_dashboard(request):
        raise HTTPException(404, "Nicht verfügbar")


@app.get("/dashboard/api/demo/rolle", include_in_schema=False, dependencies=[Depends(pruefe_dashboard_demo)])
def dashboard_demo_rolle(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    rolle = demo_rolle(request) if DEMO_COOKIE in request.cookies else Rolle.ADMIN
    return {"rolle": rolle, "mitglied_verfuegbar": bool(demo_zaehlpunkt())}


@app.post("/dashboard/api/demo/rolle", include_in_schema=False, dependencies=[Depends(pruefe_dashboard_demo)])
def dashboard_demo_rolle_wechseln(request: Request, rolle: Rolle):
    if request.headers.get("X-EG-AA-Action") != "1":
        raise HTTPException(403, "Aktion muss ausdrücklich bestätigt werden")
    if rolle == Rolle.MITGLIED and not demo_zaehlpunkt():
        raise HTTPException(503, "Der Demo-Zählpunkt ist noch nicht konfiguriert")
    antwort = Response(status_code=204, headers={"Cache-Control": "no-store"})
    setze_demo_sitzung(antwort, rolle)
    return antwort


@app.get("/dashboard/api/demo/messreihen", include_in_schema=False, dependencies=[Depends(pruefe_dashboard_demo)])
def dashboard_demo_messreihen(request: Request, response: Response):
    return lade_mitglied_messreihen(benutzer_der_eg(request, None), response)


@app.get("/dashboard/api/messreihen", include_in_schema=False)
def dashboard_mitglied_messreihen(
    response: Response, benutzer: Benutzer = Depends(benutzer_der_eg)
):
    return lade_mitglied_messreihen(benutzer, response)


def lade_mitglied_messreihen(benutzer: Benutzer, response: Response):
    if benutzer.rolle != Rolle.MITGLIED:
        raise HTTPException(403, "Diese Ansicht ist Mitgliedern vorbehalten")
    response.headers["Cache-Control"] = "no-store"
    if not benutzer.erlaubte_zaehlpunkte:
        return {"messreihen": []}
    try:
        messreihen = [
            {"anker_id": reihe["rtId"], "obis_code": reihe["obisCode"]}
            for reihe in lade_messdaten_anker()
            if darf_zaehlpunkt_sehen(benutzer, reihe["parent"]["items"][0]["rtId"])
        ]
    except (httpx.HTTPError, RuntimeError, KeyError, TypeError, IndexError) as fehler:
        raise HTTPException(502, "Messreihen konnten nicht geladen werden") from fehler
    return {"messreihen": sorted(messreihen, key=lambda reihe: reihe["obis_code"])}


def datenqualitaet_zeitraum_stream(von: dt.date, bis: dt.date):
    """Liefert je abgeschlossenem Prüftag eine JSON-Zeile."""
    datum = von
    try:
        url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
        with httpx.Client(timeout=30, headers={"Authorization": f"Bearer {token()}"}) as client:
            abfrage = partial(octomesh_abfrage, client, url)
            stammdaten = abfrage(STAMMDATEN)["runtime"]
            for offset in range((bis - von).days + 1):
                datum = von + dt.timedelta(days=offset)
                client.headers["Authorization"] = f"Bearer {token()}"
                tag = pruefe_stammdaten_tag(abfrage, ARCHIVE_ID, stammdaten, datum)
                qualitaet = [zeile["datenqualitaet"] for zeile in tag["ergebnisse"]]
                ergebnis = {
                    "datum": datum.isoformat(),
                    "messreihen": tag["anzahl_anker"],
                    "vollstaendig": tag["zusammenfassung"]["vollstaendig"],
                    "unvollstaendig": tag["zusammenfassung"]["unvollstaendig"],
                    **{
                        feld: sum(reihe[feld] for reihe in qualitaet)
                        for feld in ("fehlende_intervalle", "doppelte_zeitstempel", "ungueltige_intervalle")
                    },
                }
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


AKTIONSHEADER_DOKU = {"parameters": [{
    "name": "X-EG-AA-Action",
    "in": "header",
    "required": True,
    "schema": {"type": "string", "enum": ["1"]},
    "description": "Mit 1 bestätigst du die Aktion ausdrücklich.",
}]}


@app.post(
    "/dashboard/api/prognose",
    tags=["EG-AA · Prognose und Handel"],
    summary="Prognose für den Liefertag anfragen",
    openapi_extra=AKTIONSHEADER_DOKU,
)
@app.get(
    "/dashboard/api/prognose",
    tags=["EG-AA · Prognose und Handel"],
    summary="Status und Ergebnis eines Prognoseauftrags abrufen",
)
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
        position = handelsposition(auftrag) if auftrag.status == "DONE" else None
    except (httpx.HTTPError, ValueError, TypeError, KeyError, ArithmeticError) as fehler:
        raise HTTPException(502, "Prognosedienst nicht erreichbar oder Antwort ungültig") from fehler

    vergleich = None
    if auftrag.status == "DONE" and auftrag.result is not None:
        vergleich = vergleiche_mit_ist(datum, auftrag.result.netKwh)
    return {
        "auftrag": auftrag,
        "position": position,
        "lokaler_testmarkt": os.getenv("EG_PARTNER_TEST") == "1",
        "ist_vergleich": vergleich,
    }


def vergleiche_mit_ist(datum: dt.date, referenz_kwh: Decimal) -> dict:
    try:
        return lade_ist_vergleich(TENANT, datum, referenz_kwh)
    except (RuntimeError, psycopg.Error):
        log.warning("Ist-Tagesbilanz für Vergleich am %s nicht verfügbar", datum)
        return {"status": "abruf_fehler"}


@app.get("/dashboard/api/referenzhandel", include_in_schema=False)
def dashboard_referenzhandel(request: Request, datum: dt.date):
    daten = referenz_abgleich(request, datum.isoformat())
    netto = daten["positionsnetto_kwh"]
    if netto is not None:
        daten["positionsvergleich"] = vergleiche_mit_ist(datum, netto)
    return daten


@app.post(
    "/dashboard/api/testmarkt",
    tags=["EG-AA · Prognose und Handel"],
    summary="Position an den lokalen Testmarkt senden",
    openapi_extra=AKTIONSHEADER_DOKU,
)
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


def lokale_admin_testaktion(request: Request, benutzer: Benutzer | None) -> bool:
    return lokales_dashboard(request) or (
        os.getenv("EG_PARTNER_TEST") == "1"
        and dashboard_loopback(request)
        and benutzer is not None
        and benutzer.rolle == Rolle.ADMIN
    )


@app.post("/dashboard/api/testmarkt/abschluss", status_code=204, include_in_schema=False)
def dashboard_testmarkt_abschluss(
    request: Request, datum: dt.date,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if not lokale_admin_testaktion(request, benutzer) or request.headers.get("X-EG-AA-Action") != "1":
        raise HTTPException(403, "Abschluss ist nur als bestätigte lokale Aktion verfügbar")
    try:
        schliesse_lokalen_testmarkt(datum)
    except httpx.HTTPError as fehler:
        raise HTTPException(502, "Lokaler Testmarkt nicht erreichbar") from fehler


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


@app.get("/dashboard/api/importlaeufe", include_in_schema=False)
def dashboard_importlaeufe(
    request: Request,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    try:
        return {"laeufe": lade_importlaeufe(TENANT)}
    except (RuntimeError, psycopg.Error) as fehler:
        raise HTTPException(status_code=503, detail="Importprotokoll nicht verfügbar") from fehler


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


@app.get("/dashboard/api/tagesprofil", include_in_schema=False)
@app.post("/dashboard/api/tagesprofil", include_in_schema=False)
def dashboard_tagesprofil(
    request: Request,
    datum: dt.date | None = None,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if datum == dt.date.max:
        raise HTTPException(422, "Liefertag außerhalb des darstellbaren Zeitraums")
    nachladen = request.method == "POST"
    if nachladen and request.headers.get("X-EG-AA-Action") != "1":
        raise HTTPException(403, "Aktion muss ausdrücklich bestätigt werden")
    if nachladen and datum is None:
        raise HTTPException(422, "Ein Liefertag ist für den Nachimport erforderlich")
    try:
        if nachladen and datum is not None:
            importiere_viertelstunden(datum, falls_fehlend=True)
        return lade_tagesprofil(TENANT, datum)
    except PilotabgleichFehlgeschlagen as fehler:
        raise HTTPException(409, str(fehler)) from fehler
    except psycopg.Error as fehler:
        raise HTTPException(503, "Gespeicherte Viertelstundenwerte nicht verfügbar") from fehler
    except IMPORT_FEHLER as fehler:
        if not nachladen:
            raise HTTPException(503, "Gespeicherte Viertelstundenwerte nicht verfügbar") from fehler
        raise HTTPException(502, "Viertelstundenwerte konnten aus OctoMesh nicht vollständig geladen werden.") from fehler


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
    markt_test: Marktseite | None = None,
    markt_basis: Literal["beispiel"] | None = None,
    markt_abschluss: bool = False,
    markt_referenz: bool = False,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if "kundennummer" in request.query_params:
        raise HTTPException(422, "Kundenverlauf über POST /dashboard/api/grundabrechnung/kundenverlauf abrufen")
    if markt_test and not lokale_admin_testaktion(request, benutzer):
        raise HTTPException(404, "Marktvorschau nur in der lokalen Admin-Ansicht verfügbar")
    if (markt_abschluss and markt_referenz) or ((markt_abschluss or markt_referenz) and (markt_basis or markt_test)):
        raise HTTPException(422, "Bitte eine Quelle für die Marktabrechnung wählen")
    if markt_basis:
        if markt_test is None:
            raise HTTPException(422, "Für Beispielwerte eine Handelsrichtung auswählen")
        return {"marktabrechnung": marktabrechnung_mit_beispielwerten(datum, markt_test)}
    if not TENANT or not CLIENT_ID or not CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="OctoMesh ist nicht konfiguriert")
    if datum == dt.date.max:
        raise HTTPException(status_code=422, detail="Liefertag außerhalb des darstellbaren Zeitraums")
    try:
        url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
        if markt_abschluss or markt_referenz:
            abschluss = mitgliederabschluss(request, datum) if markt_referenz else lade_imc_tagesabschluss(datum)
            grundabrechnung = lade_grundabrechnung(datum, url, token(), ARCHIVE_ID, imc_abschluss=abschluss)
            if markt_referenz:
                grundabrechnung["marktabrechnung"]["modus"] = "referenz"
            if abschluss.position is not None:
                grundabrechnung["marktabrechnung"]["positionsvergleich"] = vergleiche_mit_ist(
                    datum, abschluss.position.netto_kwh,
                )
            return grundabrechnung
        if markt_test:
            return lade_grundabrechnung(datum, url, token(), ARCHIVE_ID, markt_test=markt_test)
        return lade_grundabrechnung(datum, url, token(), ARCHIVE_ID)
    except (httpx.HTTPError, RuntimeError, KeyError, TypeError, ValueError, ArithmeticError) as fehler:
        raise HTTPException(
            status_code=502, detail="Abrechnungsdaten konnten nicht vollständig geprüft werden"
        ) from fehler


class KundenverlaufAbfrage(BaseModel):
    datum: dt.date
    kundennummer: str = Field(min_length=1, max_length=128)


@app.post("/dashboard/api/grundabrechnung/kundenverlauf", include_in_schema=False)
def dashboard_kundenverlauf(
    request: Request,
    response: Response,
    abfrage: KundenverlaufAbfrage,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    if not TENANT or not CLIENT_ID or not CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="OctoMesh ist nicht konfiguriert")
    if not dt.date.min + dt.timedelta(days=29) <= abfrage.datum < dt.date.max:
        raise HTTPException(status_code=422, detail="Liefertag außerhalb des darstellbaren Zeitraums")
    try:
        url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
        ergebnis = lade_grundabrechnung(abfrage.datum, url, token(), ARCHIVE_ID, abfrage.kundennummer)
    except KundeNichtGefunden as fehler:
        raise HTTPException(status_code=404, detail=str(fehler)) from fehler
    except (httpx.HTTPError, RuntimeError, KeyError, TypeError, ValueError, ArithmeticError) as fehler:
        raise HTTPException(
            status_code=502, detail="Abrechnungsdaten konnten nicht vollständig geprüft werden"
        ) from fehler
    response.headers["Cache-Control"] = "no-store"
    return ergebnis


@app.get("/dashboard/api/uebersicht", include_in_schema=False)
def dashboard_uebersicht(
    request: Request,
    datum: dt.date,
    benutzer: Benutzer | None = Depends(authentifiziere_benutzer),
):
    pruefe_dashboard_zugriff(request, benutzer)
    jetzt = dt.datetime.now(dt.timezone.utc)
    heute = jetzt.astimezone(ZEITZONE).date()
    ergebnis = {
        "mandant": TENANT, "datum": datum.isoformat(), "tagesbilanz": None,
        "bilanzfehler": None, "datenqualitaet": None, "rohmengen": None,
        "werte_ausserhalb_l1_l2": None,
    }
    if datum > heute:
        return {**ergebnis, "status": "zukunft", "termine": {}, "postgresql_status": None}

    geplant = termine(datum)
    ergebnis["termine"] = geplant
    if datum == heute:
        return {**ergebnis, "status": "laeuft", "postgresql_status": "nicht_faellig"}

    try:
        speicherstatus = lade_tagesimport(TENANT, datum)
    except (RuntimeError, psycopg.Error):
        speicherstatus = "db_fehler"
    if speicherstatus == "nicht_importiert" and jetzt < geplant["import"]:
        speicherstatus = "nicht_faellig"
    ergebnis["postgresql_status"] = speicherstatus

    try:
        qualitaet = gesamtqualitaet(datum)
    except HTTPException as fehler:
        if fehler.status_code != 502:
            raise
        return {**ergebnis, "status": "abruffehler", "bilanzfehler": fehler.detail}
    ergebnis["datenqualitaet"] = qualitaet

    datensaetze = []
    try:
        if "zaehlpunkte" in qualitaet and qualitaet["anzahl_anker"]:
            datensaetze = lade_tag(datum)
            ergebnis["werte_ausserhalb_l1_l2"] = sum(zeile[9] for zeile in datensaetze)
        ergebnis["tagesbilanz"] = bilanz_mit_qualitaet(datum, qualitaet, datensaetze)
    except (httpx.HTTPError, RuntimeError):
        return {**ergebnis, "status": "abruffehler",
                "bilanzfehler": "Tagessummen konnten nicht aus OctoMesh geladen werden."}
    except (ValueError, KeyError, TypeError, ArithmeticError):
        return {**ergebnis, "status": "unvollstaendig", "bilanzfehler": "Messdaten oder Intervalle sind ungültig."}
    except HTTPException as fehler:
        if fehler.status_code not in (422, 502):
            raise
        if fehler.status_code == 502:
            return {**ergebnis, "status": "abruffehler", "bilanzfehler": fehler.detail}
        ergebnis["bilanzfehler"] = "Die vollständige Tagesbilanz ist noch nicht verfügbar."

    ergebnis["status"] = quellenstatus(qualitaet, ergebnis["tagesbilanz"], datensaetze, geplant, jetzt)
    if datensaetze and ergebnis["tagesbilanz"] is None:
        ergebnis["rohmengen"] = beobachtete_rohmengen(datensaetze)
    return ergebnis

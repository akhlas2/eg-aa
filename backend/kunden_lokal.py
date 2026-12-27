"""EG-AA-eigene Kundenkonten in der PostgreSQL-Datenbank der jeweiligen Umgebung."""
import datetime as dt
import hashlib
import secrets
import time
from collections import deque
from functools import lru_cache
from pathlib import Path
from threading import Lock

import httpx
import psycopg
from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, SecretStr

import portal_oidc as portal
from data_quality import VIERTELSTUNDE, ZEITZONE, tagesfenster
from grundabrechnung import (
    ANGEBOT, GESAMTERZEUGUNG, GESAMTVERBRAUCH, STAMMDATEN, UEBERSCHUSS, VERBRAUCH,
    berechne_euro_vorschau, einziger_verweis, lade_messreihe, messreihen_am_tag,
    octomesh_abfrage, summiere_intervalle, vollstaendige_liste, vollstaendige_menge,
)
from kundenzeitraum import eigener_zeitraum
from octomesh_oauth import ARCHIVE_ID, ASSETS_URL, TENANT, token
from permissions import Benutzer, Rolle
from tagessummen_db import verbinde_tagessummen

router = APIRouter(include_in_schema=False)
versuche = deque()
login_sperre = Lock()


# Nur der Listenvergleich ignoriert Schreibweise und äußere Leerzeichen.
SPERRLISTE = frozenset(Path(__file__).with_name("passwortsperre.sha256").read_text("ascii").splitlines())
if len(SPERRLISTE) < 3000 or any(len(wert) != 64 for wert in SPERRLISTE):
    raise RuntimeError("Passwortsperrliste unvollständig")


def zu_haeufig(wert: str) -> bool:
    norm = wert.strip().casefold()
    return len(set(norm)) <= 1 or hashlib.sha256(norm.encode()).hexdigest() in SPERRLISTE


def startpasswort() -> str:
    while True:
        wert = secrets.token_urlsafe(18)
        if not zu_haeufig(wert):
            return wert


class Zugang(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nummer: str = Field(pattern=r"^[0-9]{1,20}$")
    passwort: SecretStr = Field(min_length=1, max_length=128)


def passworthash(passwort: str, salz: bytes) -> bytes:
    return hashlib.scrypt(passwort.encode(), salt=salz, n=2**17, r=8, p=1, maxmem=256 * 1024**2)


@lru_cache(maxsize=1)
def kontoschema():
    """Kontentabelle beim ersten Zugriff vorbereiten, bestehende Konten erhalten."""
    with verbinde_tagessummen() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS lokale_kundenkonten (
            mandant text NOT NULL CHECK (mandant = 'eg-aa'),
            kundennummer text NOT NULL,
            kunde_id text NOT NULL UNIQUE,
            salz bytea NOT NULL,
            passworthash bytea NOT NULL,
            PRIMARY KEY (mandant, kundennummer)
        )""")
        db.execute("""ALTER TABLE lokale_kundenkonten
                      ADD COLUMN IF NOT EXISTS gesperrt boolean NOT NULL DEFAULT false""")
        # Erst danach den Default setzen, damit Bestandskonten unbefristet bleiben.
        db.execute("""ALTER TABLE lokale_kundenkonten
                      ADD COLUMN IF NOT EXISTS start_gueltig_bis timestamptz""")
        db.execute("""ALTER TABLE lokale_kundenkonten ALTER COLUMN start_gueltig_bis
                      SET DEFAULT (statement_timestamp() + INTERVAL '5 months')""")


def lokales_konto(nummer: str, passwort: str) -> str | None:
    kontoschema()
    with verbinde_tagessummen() as db:
        zeile = db.execute(
            "SELECT kunde_id, salz, passworthash FROM lokale_kundenkonten "
            "WHERE mandant = %s AND kundennummer = %s AND NOT gesperrt "
            "AND (start_gueltig_bis IS NULL OR start_gueltig_bis > statement_timestamp())", (TENANT, nummer),
        ).fetchone()
    kunde, salz, erwartet = zeile or (None, bytes(16), bytes(64))
    if secrets.compare_digest(passworthash(passwort, salz), erwartet) and kunde:
        return kunde
    return None


def kundenanfrage(request: Request):
    if not portal.kundenlogin_aktiv(request):
        raise portal.fehler(404, "Nicht verfügbar")
    return portal.einstellungen()


def sitzungen_beenden(nummer, kunde):
    with portal.sperre:
        for key, sitzung in list(portal.sitzungen.items()):
            if sitzung.kundenkonto == (nummer, kunde):
                portal.sitzungen.pop(key)


def pruefe_ursprung(request, cfg):
    if request.headers.get("origin") != cfg.origin or request.headers.get("x-eg-aa-action") != "1":
        raise portal.fehler(403, "Ungültiger Ursprung")


def versuch_zaehlen(nummer):
    # Unter login_sperre. Die Liste enthält nur offene bzw. fehlgeschlagene Versuche.
    jetzt = time.monotonic()
    while versuche and versuche[0][0] <= jetzt - 60:
        versuche.popleft()
    if len(versuche) >= 30 or sum(nr == nummer for _, nr in versuche) >= 5:
        raise portal.fehler(429, "Zu viele Versuche. Bitte eine Minute warten.")
    versuche.append((jetzt, nummer))


def versuche_zuruecksetzen(nummer):
    rest = [eintrag for eintrag in versuche if eintrag[1] != nummer]
    versuche.clear()
    versuche.extend(rest)


@router.post("/auth/kunde")
async def kundenlogin(request: Request, response: Response):
    cfg = kundenanfrage(request)
    pruefe_ursprung(request, cfg)
    if portal.aktuelle_sitzung(request, cfg):
        raise portal.fehler(409, "Bitte zuerst abmelden.")
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise portal.fehler(415, "JSON erforderlich.")
    try:
        zugang = Zugang.model_validate_json(await request.body())
    except ValueError:
        raise portal.fehler(400, "Kundennummer und Passwort prüfen.") from None
    return await run_in_threadpool(pruefe_und_starte, zugang, request, response, cfg)


def pruefe_und_starte(zugang, request, response, cfg):
    # Ein Backend-Prozess je Umgebung. Teure Passwortprüfungen nacheinander ausführen.
    with login_sperre:
        versuch_zaehlen(zugang.nummer)
        try:
            konto = lokales_konto(zugang.nummer, zugang.passwort.get_secret_value())
        except (psycopg.Error, RuntimeError):
            raise portal.fehler(503, "Kundenanmeldung derzeit nicht verfügbar.") from None
        if not konto:
            raise portal.fehler(401, "Kundennummer oder Passwort falsch.")
        versuche_zuruecksetzen(zugang.nummer)
        return starte_sitzung(konto, zugang.nummer, request, response, cfg)


def starte_sitzung(kunde, nummer, request, response, cfg):
    # Keine allgemeinen Messreihenrechte. Die Tagesansicht prüft den Eigentümer live.
    benutzer = Benutzer("lokal:" + kunde, Rolle.MITGLIED, set(), TENANT)
    sitzung = portal.Sitzung(benutzer, "Kunde " + nummer, None,
                             time.time() + portal.SESSION_TTL, (nummer, kunde))
    key = secrets.token_urlsafe(32)
    with portal.sperre:
        portal.ausstehend.pop(request.cookies.get(cfg.cookie("login"), ""), None)
    portal.speichern(portal.sitzungen, key, sitzung)
    response.headers.update(portal.PRIVAT)
    portal.cookie_loeschen(response, cfg, "login")
    portal.cookie_setzen(response, cfg, "portal", key, portal.SESSION_TTL)
    return {"angemeldet": True}


class Passwortwechsel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bisher: SecretStr = Field(min_length=1, max_length=128)
    neu: SecretStr = Field(min_length=15, max_length=128)
    bestaetigung: SecretStr = Field(min_length=15, max_length=128)


@router.post("/auth/kunde/passwort")
async def passwort_aendern(request: Request, response: Response):
    cfg = kundenanfrage(request)
    pruefe_ursprung(request, cfg)
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise portal.fehler(415, "JSON erforderlich.")
    try:
        daten = Passwortwechsel.model_validate_json(await request.body())
    except ValueError:
        # Validierungsfehler niemals zusammen mit den Eingaben zurückgeben.
        raise portal.fehler(400, "Alle Felder ausfüllen. Neues Passwort mit 15 bis 128 Zeichen wählen.") from None
    if daten.neu != daten.bestaetigung:
        raise portal.fehler(400, "Die neuen Passwörter stimmen nicht überein.")
    if daten.neu == daten.bisher or not daten.neu.get_secret_value().strip():
        raise portal.fehler(400, "Bitte ein anderes, nicht leeres Passwort wählen.")
    if zu_haeufig(daten.neu.get_secret_value()):
        raise portal.fehler(400, "Dieses Passwort ist zu häufig oder zu einfach. Bitte ein anderes wählen.")
    return await run_in_threadpool(wechsel_speichern, daten, request, response, cfg)


def wechsel_speichern(daten, request, response, cfg):
    with login_sperre:
        sitzung = portal.aktuelle_sitzung(request, cfg)
        if (not sitzung or not sitzung.kundenkonto or sitzung.benutzer.rolle != Rolle.MITGLIED
                or sitzung.benutzer.mandant != TENANT):
            raise portal.fehler(403, "Bitte erneut als Kunde anmelden.")
        nummer, kunde = sitzung.kundenkonto
        versuch_zaehlen(nummer)
        try:
            kontoschema()
            with verbinde_tagessummen() as db:
                zeile = db.execute("""SELECT salz, passworthash FROM lokale_kundenkonten
                    WHERE mandant = %s AND kundennummer = %s AND kunde_id = %s AND NOT gesperrt
                    AND (start_gueltig_bis IS NULL OR start_gueltig_bis > statement_timestamp())
                    FOR UPDATE""", (TENANT, nummer, kunde)).fetchone()
                if not zeile or not secrets.compare_digest(
                    passworthash(daten.bisher.get_secret_value(), zeile[0]), zeile[1]
                ):
                    raise portal.fehler(401, "Das aktuelle Passwort ist falsch.")
                salz = secrets.token_bytes(16)
                digest = passworthash(daten.neu.get_secret_value(), salz)
                db.execute("""UPDATE lokale_kundenkonten
                    SET salz = %s, passworthash = %s, start_gueltig_bis = NULL
                    WHERE mandant = %s AND kundennummer = %s AND kunde_id = %s""",
                    (salz, digest, TENANT, nummer, kunde))
        except (psycopg.Error, RuntimeError):
            raise portal.fehler(503, "Das Passwort konnte nicht geändert werden.") from None
        versuche_zuruecksetzen(nummer)
        sitzungen_beenden(nummer, kunde)
        return starte_sitzung(kunde, nummer, request, response, cfg)


def eigene_viertelstunden(zeiten, erwartet, reihen):
    """OctoMesh liefert Intervallenden. Nur eigene, teilnehmende Intervalle auswerten."""
    werte = []
    for ende in sorted(zeiten):
        eintrag = {"beginn": ende - VIERTELSTUNDE, "teilnahme": ende in erwartet}
        for feld, register in (("gesamt", reihen[:1]), ("anteil", reihen[1:])):
            menge = summiere_intervalle([ende], register) if ende in erwartet else None
            eintrag[feld + "_kwh"] = menge["kwh"] if menge else None
        werte.append(eintrag)
    return werte


def eigene_anlagen(konto, abfrage):
    nummer, kunde_id = konto
    daten = abfrage(STAMMDATEN, {"kundendetails": True})["runtime"]
    kunden = vollstaendige_liste(daten["energyCommunityCustomer"])
    if [k["rtId"] for k in kunden if k["customerNumber"] == nummer] != [kunde_id]:
        raise portal.fehler(403, "Kundenzuordnung nicht eindeutig.")
    eigentuemer = {}
    anlagen = {}
    for kunde in kunden:
        for anlage in vollstaendige_liste(kunde["facilities"]):
            if anlage["rtId"] in eigentuemer:
                raise ValueError("Anlage mehrfach zugeordnet")
            eigentuemer[anlage["rtId"]] = kunde["rtId"]
            if kunde["rtId"] == kunde_id:
                anlagen[anlage["rtId"]] = {
                    "name": anlage.get("name") or "Anlage",
                    "typ": anlage.get("facilityType"),
                    "zaehlpunkte": [],
                }

    return daten, anlagen


def eigener_tag(datum, konto, abfrage):
    daten, anlagen = eigene_anlagen(konto, abfrage)
    von, bis = tagesfenster(datum)
    zeiten = {von + i * VIERTELSTUNDE for i in range(1, (bis - von) // VIERTELSTUNDE + 1)}
    summen = {"verbrauch": [], "erzeugung": [], "gesamtverbrauch": [], "gesamterzeugung": []}
    punkte = []
    for punkt, erwartet, anker in messreihen_am_tag(daten, zeiten):
        anlage = anlagen.get(einziger_verweis(punkt["parent"]))
        if anlage is None:
            continue
        erzeuger = GESAMTERZEUGUNG in anker
        seite = "erzeugung" if erzeuger else "verbrauch"
        beginn = min((
            dt.datetime.fromisoformat(periode["timeRange"]["from"]).astimezone(ZEITZONE).date()
            for periode in vollstaendige_liste(punkt["periods"])
        ), default=None)
        identitaet = {"name": punkt["name"], "nummer": punkt["meteringPointNumber"], "richtung": seite}
        anlage["zaehlpunkte"].append({
            **identitaet, "status": punkt["state"], "datenquelle": punkt.get("meteringDataSource"),
            "teilnahmefaktor": punkt.get("partitionFactor"), "erste_teilnahme": beginn,
            "am_liefertag": bool(erwartet),
        })
        if not erwartet:
            continue
        brutto = GESAMTERZEUGUNG if erzeuger else GESAMTVERBRAUCH
        verteilt = (ANGEBOT, UEBERSCHUSS) if erzeuger else (VERBRAUCH,)
        reihen = [
            lade_messreihe(abfrage, ARCHIVE_ID, anker.get(code) or None, von, bis, zeiten)
            for code in (brutto, *verteilt)
        ]
        menge = summiere_intervalle(erwartet, reihen[:1])
        anteil = summiere_intervalle(erwartet, reihen[1:])
        summen["gesamt" + seite].append(menge)
        summen[seite].append(anteil)
        punkte.append({
            **identitaet, "gesamt": menge, "anteil": anteil,
            "viertelstunden": eigene_viertelstunden(zeiten, erwartet, reihen),
        })
    zeile = {feld + "_kwh": vollstaendige_menge(mengen) for feld, mengen in summen.items()}
    vorschau = berechne_euro_vorschau([zeile], vollstaendige_liste(daten["energyCommunityEnergyPrice"]))
    return {
        "datum": datum, "punkte": punkte, "anlagen": list(anlagen.values()),
        "tarife_eur_pro_kwh": vorschau["tarife_eur_pro_kwh"], **zeile,
    }


@router.get("/dashboard/api/mein-tag")
def mein_tag(request: Request, response: Response, datum: dt.date):
    return kundenwerte(request, response, datum, None)


@router.get("/dashboard/api/mein-zeitraum")
def mein_zeitraum(request: Request, response: Response, datum: dt.date, zeitraum: str):
    if zeitraum not in ("monat", "jahr"):
        raise portal.fehler(422, "Monat oder Jahr wählen.")
    return kundenwerte(request, response, datum, zeitraum)


def kundenwerte(request, response, datum, zeitraum):
    cfg = kundenanfrage(request)
    sitzung = portal.aktuelle_sitzung(request, cfg)
    if (not sitzung or not sitzung.kundenkonto or sitzung.benutzer.rolle != Rolle.MITGLIED
            or sitzung.benutzer.mandant != TENANT):
        raise portal.fehler(403, "Kundenanmeldung erforderlich.")
    erlaubt = {"datum", "zeitraum"} if zeitraum else {"datum"}
    if set(request.query_params) != erlaubt or len(request.query_params.multi_items()) != len(erlaubt):
        raise portal.fehler(400, "Ungültige oder doppelte Parameter.")
    jetzt = dt.datetime.now(ZEITZONE)
    if datum < dt.date(2000, 1, 1) or datum > jetzt.date():
        raise portal.fehler(422, "Ungültiger Liefertag.")
    response.headers.update(portal.PRIVAT)
    try:
        with httpx.Client(timeout=15, headers={"Authorization": f"Bearer {token()}"}) as client:
            url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"

            def abfrage(query, args=None):
                return octomesh_abfrage(client, url, query, args)

            if not zeitraum:
                return eigener_tag(datum, sitzung.kundenkonto, abfrage)
            daten, anlagen = eigene_anlagen(sitzung.kundenkonto, abfrage)
        return eigener_zeitraum(datum, zeitraum, TENANT, daten, anlagen, jetzt)
    except psycopg.Error:
        raise portal.fehler(503, "Gespeicherte Tageswerte derzeit nicht verfügbar.") from None
    except (httpx.HTTPError, RuntimeError, KeyError, TypeError, ValueError, ArithmeticError):
        raise portal.fehler(502, "Eigene Messdaten konnten nicht geprüft werden.") from None

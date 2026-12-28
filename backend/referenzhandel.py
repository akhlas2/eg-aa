"""Zugriff auf den Referenzmarkt im Adminportal."""
import datetime as dt
import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4
import sqlite3
from contextlib import closing
from threading import Lock

import httpx
from dotenv import dotenv_values
from fastapi import APIRouter, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter

import portal_oidc as portal
from dashboard_demo import dashboard_loopback
from marktabrechnung import IMCTagesposition, IMCTagesabschluss, Tagesgeschaeft, pruefe_tagesgeschaefte
from permissions import Rolle

router = APIRouter(include_in_schema=False)
FH = os.getenv("EG_REFERENZHANDEL") == "fh"
PORTAL = "https://eg-aa-portal.machasing.com"
DATEI = Path("/run/referenz/config") if FH else Path(__file__).resolve().parents[1] / ".env.referenz"
HOST = "https://referenz-handel.machasing.com"
Preis = Annotated[Decimal, Field(ge=0, le=100, multiple_of=Decimal("0.00001"))]


class Preise(BaseModel):
    deliveryDate: dt.date
    buyPriceEurPerKwh: Preis | None
    sellPriceEurPerKwh: Preis | None
    reservePriceEurPerKwh: Preis | None


class Markt(BaseModel):
    deliveryDate: dt.date
    resolution: Literal["DAY"]
    status: Literal["OPEN", "CLOSED", "SETTLED", "FAILED"]
    closesAt: AwareDatetime
    prices: Preise | None = None


class Position(IMCTagesposition):
    priceExpectationEurPerKwh: Preis | None = None


def lesen(client, pfad, **params):
    antwort = client.get(pfad, params=params)
    if antwort.status_code == 404 and pfad.startswith("/markets/") and pfad.count("/") == 2:
        raise HTTPException(404, "Für diesen Liefertag wurde kein Markt gefunden.")
    if antwort.status_code != 200:
        grund = {
            401: "API-Key abgewiesen.", 403: "Kein Zugriff für diese Gemeinschaft.",
            404: "Markt oder Ressource nicht gefunden.", 429: "Bitte später aktualisieren.",
        }.get(antwort.status_code, "Abruf fehlgeschlagen.")
        raise HTTPException(502, f"Referenzhandel (HTTP {antwort.status_code}): {grund}")
    return antwort.content


@router.get("/dashboard/api/referenzhandel")
def referenzhandel(request: Request, datum: dt.date):
    return abgleich(request, datum.isoformat())


def mitgliederabschluss(request, datum):
    if datum == TESTTAG:
        raise HTTPException(422, "Dieser Testtag ist von der Mitgliederabrechnung ausgeschlossen.")
    return abgleich(request, datum.isoformat(), mitglieder=True)


def abgleich(request, datum, auftrag=None, *, mitglieder=False):
    if FH:
        erlaubt = request.url.netloc == "eg-aa-portal.machasing.com" and portal.kundenlogin_aktiv(request)
    else:
        erlaubt = dashboard_loopback(request) and request.url.netloc == "localhost:8000"
    if not erlaubt or not DATEI.is_file():
        raise HTTPException(404, "Referenzhandel nicht eingerichtet.")
    admin = portal.portal_benutzer(request)
    if not admin or admin.rolle != Rolle.ADMIN or admin.mandant != "eg-aa":
        raise HTTPException(403, "Bitte als EG-AA-Admin über OctoMesh anmelden.")
    try:
        cfg = dotenv_values(DATEI, interpolate=False)
        eg = UUID(cfg["EG_REF_ID"] or "")
        test = UUID(cfg["EG_REF_TESTPOSITION"] or "")
        key = cfg["EG_REF_KEY"]
        if not key:
            raise ValueError
    except (OSError, KeyError, ValueError):
        raise HTTPException(503, "Referenzkonfiguration prüfen.") from None

    try:
        with httpx.Client(base_url=HOST, headers={"X-API-Key": key, "Accept": "application/json"},
                          timeout=15, follow_redirects=False, trust_env=False) as client:
            ich = json.loads(lesen(client, "/me"))
            gruppe = ich["energyCommunity"]
            if (ich["role"] != "ENERGY_COMMUNITY" or gruppe["status"] != "ACTIVE"
                    or gruppe["communityCode"] != "eg-aa" or gruppe["id"] != str(eg)):
                raise HTTPException(502, "Die Plattform bestätigt keine aktive EG-AA-Identität.")
            markt = Markt.model_validate_json(lesen(client, f"/markets/{datum}"))
            if markt.deliveryDate.isoformat() != datum or (markt.prices and markt.prices.deliveryDate != markt.deliveryDate):
                raise ValueError
            liste = TypeAdapter(list[Position]).validate_json(lesen(client, "/positions", deliveryDate=datum))
            if len(liste) > 1 or any(p.energyCommunityId != eg or p.deliveryDate != markt.deliveryDate for p in liste):
                raise ValueError
            pos = liste[0] if liste else None
            if auftrag:
                return senden(client, markt, eg, test, pos, auftrag)
            if mitglieder and pos and pos.id == test:
                raise HTTPException(409, "Testposition von der Mitgliederabrechnung ausgeschlossen.")
            ergebnis = ergaenze_abschluss(client, markt, pos)
            if mitglieder:
                if not ergebnis:
                    raise HTTPException(409, "Keine abgeschlossene Referenzposition für diesen Tag.")
                return IMCTagesabschluss(status="abgeschlossen", lokal=False, position=pos,
                                         geschaefte=ergebnis["buchungen"])
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "Abschluss konnte nicht lokal gespeichert werden.") from None
    except httpx.RequestError:
        raise HTTPException(502, "Referenzmarkt nicht erreichbar. Internet und FH-VPN prüfen.") from None
    except (ValueError, KeyError, TypeError):
        raise HTTPException(502, "Die Plattformantwort passt nicht zur EG oder zum Tagesmarkt.") from None
    if ergebnis:
        ergebnis["buchungen"] = [t.model_dump(exclude={"energyCommunityId"}) for t in ergebnis["buchungen"]]
    return {"abschluss": ergebnis, "markt": markt, "position": pos.model_dump(exclude={"energyCommunityId"}) if pos else None,
            "manueller_test": bool(pos and pos.id == test)}


TESTTAG = dt.date(2026, 11, 20)
JOURNAL = Path("/daten/referenz.sqlite3") if FH else Path.home() / ".local/state/eg-aa/referenz.sqlite3"
SPERRE = Lock()


class Vorher(BaseModel):
    id: UUID
    deliveryDate: dt.date
    intervalStart: None
    status: Literal["OPEN"]
    type: Literal["OFFER", "DEMAND"]
    quantityKwh: Decimal
    priceExpectationEurPerKwh: Preis | None = None


class Auftrag(BaseModel, extra="forbid"):
    aktion: Literal["neu", "aendern", "storno"]
    bestaetigt: Literal[True]
    vorher: Vorher | None = None
    type: Literal["OFFER", "DEMAND"] | None = None
    quantityKwh: Decimal | None = Field(default=None, gt=0, le=1000000, multiple_of=Decimal("0.001"))
    priceExpectationEurPerKwh: Preis | None = None


@router.post("/dashboard/api/referenzhandel/position")
def verwalten(request: Request, datum: dt.date, auftrag: Auftrag):
    if (request.headers.get("origin") != (PORTAL if FH else "http://localhost:8000")
            or request.headers.get("X-EG-AA-Action") != "1"):
        raise HTTPException(403, "Nur aus dem Dashboard möglich.")
    if datum == TESTTAG:
        raise HTTPException(422, "Dieser Testtag ist schreibgeschützt.")
    with SPERRE:
        try:
            return abgleich(request, datum.isoformat(), auftrag)
        except (sqlite3.Error, OSError):
            raise HTTPException(503, "Journal nicht verfügbar. Vor erneutem Versuch Position prüfen.") from None


def senden(client, markt, eg, test, pos, a):
    tag = markt.deliveryDate.isoformat()
    if markt.status != "OPEN" or markt.closesAt <= dt.datetime.now(dt.timezone.utc):
        raise HTTPException(409, "Annahmeschluss erreicht oder Markt geschlossen.")
    aktuell = pos.model_dump(exclude={"energyCommunityId"}) if pos else None
    vorher = a.vorher.model_dump() if a.vorher else None
    if (aktuell != vorher or (pos is None) != (a.aktion == "neu")
            or pos and (pos.id == test or pos.status != "OPEN")):
        raise HTTPException(409, "Position geändert oder gesperrt. Bitte aktualisieren.")
    methode = {"neu": "POST", "aendern": "PUT", "storno": "DELETE"}[a.aktion]
    pfad = f"/positions/{pos.id}" if pos else "/positions"
    body = {}
    if methode != "DELETE":
        if not a.type or a.quantityKwh is None or pos and pos.type != a.type:
            raise HTTPException(422, "Richtung und Menge prüfen.")
        if not pos:
            body.update(deliveryDate=tag, type=a.type)
        body["quantityKwh"] = float(a.quantityKwh)
        if a.priceExpectationEurPerKwh is not None:
            if a.type != "OFFER":
                raise HTTPException(422, "Preis nur bei Angebot möglich.")
            body["priceExpectationEurPerKwh"] = float(a.priceExpectationEurPerKwh)
        if pos and (pos.quantityKwh, pos.priceExpectationEurPerKwh) == (a.quantityKwh, a.priceExpectationEurPerKwh):
            raise HTTPException(409, "Keine Änderung.")
    inhalt = json.dumps(body, separators=(",", ":")) if body else None
    JOURNAL.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(JOURNAL)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS auftraege (
            id TEXT PRIMARY KEY, eg TEXT, tag TEXT, methode TEXT, pfad TEXT,
            body TEXT, status TEXT, position TEXT, zeit TEXT DEFAULT CURRENT_TIMESTAMP)""")
        # Bei unklarer POST-Antwort nur dieselbe UUID und denselben Body erneut senden.
        offen = db.execute("""SELECT id, body FROM auftraege WHERE eg=? AND tag=?
            AND methode='POST' AND status='unklar'""", (str(eg), tag)).fetchone()
        headers = {}
        if offen and not pos:
            nr, alt = offen
            if alt != inhalt:
                raise HTTPException(409, "Einreichung unklar. Nur identischen Auftrag wiederholen.")
        else:
            nr = str(uuid4())
            db.execute("INSERT INTO auftraege VALUES (?,?,?,?,?,?,'unklar',NULL,CURRENT_TIMESTAMP)",
                       (nr, str(eg), tag, methode, pfad, inhalt))
            db.commit()
        if not pos:
            headers["Idempotency-Key"] = nr
        if inhalt:
            headers["Content-Type"] = "application/json"
        try:
            r = client.request(methode, pfad, headers=headers, content=inhalt)
            if 400 <= r.status_code < 500 and r.status_code not in (408, 429):
                db.execute("UPDATE auftraege SET status=? WHERE id=?", (str(r.status_code), nr))
                db.commit()
                raise HTTPException(409, f"Plattform meldet HTTP {r.status_code}. Bitte Position und Eingaben prüfen.")
            if r.status_code != (200 if pos else 201):
                raise ValueError
            neu = Position.model_validate_json(r.content)
            if (neu.energyCommunityId != eg or neu.deliveryDate != markt.deliveryDate or neu.id == test
                    or pos and neu.id != pos.id
                    or (methode == "DELETE" and neu.status != "CANCELLED")
                    or (methode != "DELETE" and (neu.status, neu.type, neu.quantityKwh, neu.priceExpectationEurPerKwh)
                        != ("OPEN", a.type, a.quantityKwh, a.priceExpectationEurPerKwh))):
                raise ValueError
        except (httpx.RequestError, ValueError):
            raise HTTPException(502, "Ergebnis unklar. Zuerst aktualisieren und Position prüfen.") from None
        db.execute("UPDATE auftraege SET status='ok', position=? WHERE id=?", (neu.model_dump_json(), nr))
        db.commit()
        return {"status": neu.status}


class Zuteilung(BaseModel):
    deliveryDate: dt.date
    intervalStart: None
    positionId: UUID
    energyCommunityId: UUID
    type: Literal["OFFER", "DEMAND"]
    requestedKwh: Decimal = Field(gt=0, le=1000000, multiple_of=Decimal("0.001"))
    allocatedKwh: Decimal = Field(ge=0, le=1000000, multiple_of=Decimal("0.001"))
    reason: Literal["FULLY_ALLOCATED", "PARTIALLY_ALLOCATED", "NOT_ALLOCATED", "NOT_NEEDED", "RESERVE_SHORTAGE"]


def ergaenze_abschluss(client, markt, pos):
    if markt.status != "SETTLED" or not pos or pos.status in ("CANCELLED", "REJECTED"):
        return None
    if pos.status != "PROCESSED":
        raise ValueError
    basis = f"/markets/{markt.deliveryDate}"
    z, = TypeAdapter(list[Zuteilung]).validate_json(lesen(client, basis + "/allocations"))
    trades = TypeAdapter(list[Tagesgeschaeft]).validate_json(lesen(client, basis + "/trades"))
    pruefe_tagesgeschaefte(markt.deliveryDate, pos.seite, pos.energyCommunityId, pos.id, trades)
    if (z.deliveryDate != markt.deliveryDate or z.positionId != pos.id or z.energyCommunityId != pos.energyCommunityId
            or z.type != pos.type or z.requestedKwh != pos.quantityKwh or z.allocatedKwh > z.requestedKwh
            or sum((t.quantityKwh for t in trades), Decimal(0)) != z.allocatedKwh):
        raise ValueError
    preis = None
    if markt.prices:
        preis = markt.prices.buyPriceEurPerKwh if pos.type == "OFFER" else markt.prices.sellPriceEurPerKwh
    if any(t.priceEurPerKwh != preis for t in trades):
        raise ValueError
    speichere_abschluss(z, trades)
    return {"zugeteilt_kwh": z.allocatedKwh, "grund": z.reason, "buchungen": trades,
            "betrag_eur": sum((t.amountEur for t in trades), Decimal(0))}


def speichere_abschluss(z, trades):
    """Unveränderliche Abschlüsse. Auch eine Nullzuteilung wird gespeichert."""
    JOURNAL.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(JOURNAL)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS zuteilungen (
            plattform TEXT, position TEXT, daten TEXT NOT NULL, PRIMARY KEY(plattform, position))""")
        db.execute("""CREATE TABLE IF NOT EXISTS buchungen (
            plattform TEXT, id TEXT, position TEXT, daten TEXT NOT NULL, PRIMARY KEY(plattform, id))""")
        pid = str(z.positionId)
        db.execute("BEGIN IMMEDIATE")
        alt = db.execute("SELECT daten FROM zuteilungen WHERE plattform=? AND position=?", (HOST, pid)).fetchone()
        if alt:
            zeilen = db.execute("SELECT daten FROM buchungen WHERE plattform=? AND position=?", (HOST, pid))
            vorher = [Tagesgeschaeft.model_validate_json(row[0]) for row in zeilen]
            if (Zuteilung.model_validate_json(alt[0]) != z
                    or {t.id: t for t in vorher} != {t.id: t for t in trades}):
                raise HTTPException(409, "Abschluss weicht von gespeicherten Buchungen ab. Bitte prüfen.")
            return
        db.execute("INSERT INTO zuteilungen VALUES (?,?,?)", (HOST, pid, z.model_dump_json()))
        db.executemany("INSERT INTO buchungen VALUES (?,?,?,?)",
                       [(HOST, str(t.id), pid, t.model_dump_json()) for t in trades])

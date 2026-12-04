"""HTTP-Clients für AIT v1.0 und den IMC-Vertrag v0.3.1."""

import datetime as dt
import os
from decimal import Decimal, ROUND_HALF_UP
from uuid import NAMESPACE_URL, UUID, uuid5

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, TypeAdapter
from typing import Literal
from urllib.parse import urlsplit

from marktabrechnung import IMCTagesabschluss, IMCTagesposition, Tagesgeschaeft, pruefe_tagesgeschaefte

LOKALE_IMC_EG = UUID(int=1)
IMC_POSITIONEN = TypeAdapter(list[IMCTagesposition])
IMC_GESCHAEFTE = TypeAdapter(list[Tagesgeschaeft])

class ForecastQualitaet(BaseModel):
    backtestMaeNetKwh: float | None
    backtestDays: int


class ForecastErgebnis(BaseModel):
    consumptionKwh: Decimal
    productionKwh: Decimal
    netKwh: Decimal
    dataUntil: dt.date
    modelVersion: str
    quality: ForecastQualitaet
    weatherSource: str
    weatherFallback: bool


class ForecastAuftrag(BaseModel):
    requestId: UUID
    communityId: str
    deliveryDay: dt.date
    status: Literal["PENDING", "DONE", "FAILED"]
    result: ForecastErgebnis | None = None


def auftragsnummer(mandant: str, datum: dt.date) -> UUID:
    return uuid5(NAMESPACE_URL, f"eg-aa/forecast/{mandant}/{datum}")


def partner_client(partner: str) -> httpx.Client:
    url = os.getenv(f"EG_{partner}_URL", "")
    key = os.getenv(f"EG_{partner}_API_KEY", "")
    parsed = urlsplit(url)
    testhost = {
        "AIT": "http://127.0.0.1:8001/ait",
        "IMC": "http://127.0.0.1:8001/imc",
    }[partner]
    ist_test = os.getenv("EG_PARTNER_TEST") == "1"
    if not key or (
        url.rstrip("/") != testhost if ist_test
        else parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
    ):
        raise HTTPException(503, f"{partner}-Zugang ist nicht vollständig konfiguriert")
    headers = {"Authorization": f"Bearer {key}"} if partner == "AIT" else {"X-API-Key": key}
    return httpx.Client(base_url=url.rstrip("/") + "/", headers=headers, timeout=15)


def pruefe_antwort(antwort: httpx.Response, erwartet: set[int], partner: str):
    if antwort.status_code not in erwartet:
        raise HTTPException(502, f"{partner} hat den Aufruf mit HTTP {antwort.status_code} abgewiesen")


def prognose(mandant: str, datum: dt.date, *, anfragen: bool) -> ForecastAuftrag:
    nummer = auftragsnummer(mandant, datum)
    with partner_client("AIT") as client:
        if anfragen:
            antwort = client.post("v1/forecasts", json={
                "requestId": str(nummer), "communityId": mandant, "deliveryDay": datum.isoformat(),
            })
            pruefe_antwort(antwort, {200, 202}, "AIT")
            if antwort.status_code == 202:
                bestaetigung = antwort.json()
                if bestaetigung.get("requestId") != str(nummer) or bestaetigung.get("status") != "PENDING":
                    raise ValueError("Unpassende AIT-Auftragsbestätigung")
                return ForecastAuftrag(requestId=nummer, communityId=mandant, deliveryDay=datum, status="PENDING")
        else:
            antwort = client.get(f"v1/forecasts/{nummer}")
            pruefe_antwort(antwort, {200}, "AIT")
    ergebnis = ForecastAuftrag.model_validate(antwort.json())
    if (ergebnis.requestId, ergebnis.communityId, ergebnis.deliveryDay) != (nummer, mandant, datum):
        raise ValueError("Unpassender AIT-Auftrag")
    if ergebnis.status == "DONE":
        if ergebnis.result is None or (datum - ergebnis.result.dataUntil).days < 2:
            raise ValueError("Ungültiges AIT-Ergebnis oder Stichtag nach D−2")
    elif ergebnis.result is not None:
        raise ValueError("AIT liefert ein Ergebnis ohne DONE-Status")
    return ergebnis


def handelsposition(auftrag: ForecastAuftrag) -> dict | None:
    if auftrag.status != "DONE" or auftrag.result is None:
        raise HTTPException(409, "Für den Liefertag fehlt eine abgeschlossene Prognose")
    netto = auftrag.result.netKwh
    menge = abs(netto).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    if not menge:
        return None
    if menge > 1_000_000:
        raise HTTPException(422, "Prognostizierte Menge überschreitet das Limit des Handelsvertrags")
    return {
        "deliveryDate": auftrag.deliveryDay.isoformat(),
        "type": "OFFER" if netto > 0 else "DEMAND",
        "quantityKwh": float(menge),
    }


def sende_testposition(auftrag: ForecastAuftrag) -> dict | None:
    if os.getenv("EG_PARTNER_TEST") != "1":
        raise HTTPException(403, "Positionsversand ist nur für den lokalen Testmarkt freigegeben")
    position = handelsposition(auftrag)
    if position is None:
        return None
    key = uuid5(NAMESPACE_URL, f"eg-aa/imc/v0.3.1/{auftrag.requestId}")

    with partner_client("IMC") as client:
        antwort = client.get(f"markets/{auftrag.deliveryDay}")
        pruefe_antwort(antwort, {200}, "IMC")
        markt = antwort.json()
        if markt["status"] == "SETTLED":
            bestaetigte_position = lade_imc_tagesabschluss(auftrag.deliveryDay).position
            if (
                bestaetigte_position is not None
                and bestaetigte_position.type == position["type"]
                and bestaetigte_position.quantityKwh == Decimal(str(position["quantityKwh"]))
            ):
                return {"id": str(bestaetigte_position.id), "status": bestaetigte_position.status, **position}
        schluss = dt.datetime.fromisoformat(markt["closesAt"])
        if (
            markt["deliveryDate"] != auftrag.deliveryDay.isoformat()
            or markt["resolution"] != "DAY" or markt["status"] != "OPEN"
            or schluss.tzinfo is None or schluss <= dt.datetime.now(dt.timezone.utc)
        ):
            raise HTTPException(409, "Für den Liefertag ist kein offener Tagesmarkt verfügbar")
        antwort = client.post("positions", json=position, headers={"Idempotency-Key": str(key)})
        pruefe_antwort(antwort, {201}, "IMC")
        bestaetigung = antwort.json()
        if any(bestaetigung.get(feld) != wert for feld, wert in position.items()):
            raise ValueError("IMC bestätigt eine abweichende Position")
        UUID(bestaetigung["id"])
        if bestaetigung["status"] != "OPEN":
            raise HTTPException(502, "IMC bestätigt keine offene Position")
        return {"id": bestaetigung["id"], "status": bestaetigung["status"], **position}


def lade_imc_tagesabschluss(datum: dt.date) -> IMCTagesabschluss:
    lokal = os.getenv("EG_PARTNER_TEST") == "1"
    try:
        gemeinschaft = LOKALE_IMC_EG if lokal else UUID(os.getenv("EG_IMC_COMMUNITY_ID", ""))
    except ValueError as fehler:
        raise HTTPException(503, "Die eigene IMC-Gemeinschafts-ID fehlt oder ist ungültig") from fehler

    with partner_client("IMC") as client:
        marktpfad = f"markets/{datum}"
        antwort = client.get(marktpfad)
        if antwort.status_code == 404:
            return IMCTagesabschluss(status="kein_markt", lokal=lokal)
        pruefe_antwort(antwort, {200}, "IMC")
        markt = antwort.json()
        if markt["deliveryDate"] != datum.isoformat() or markt["resolution"] != "DAY":
            raise ValueError("IMC meldet einen abweichenden Tagesmarkt")
        if markt["status"] in ("OPEN", "CLOSED"):
            return IMCTagesabschluss(status="markt_offen", lokal=lokal)
        if markt["status"] == "FAILED":
            return IMCTagesabschluss(status="markt_fehler", lokal=lokal)
        if markt["status"] != "SETTLED":
            raise ValueError("Unbekannter IMC-Marktstatus")

        params = {"energyCommunityId": str(gemeinschaft), "deliveryDate": datum.isoformat()}
        antwort = client.get("positions", params=params)
        pruefe_antwort(antwort, {200}, "IMC")
        positionen = IMC_POSITIONEN.validate_json(antwort.content)
        bestaetigte_positionen = []
        for position in positionen:
            if position.deliveryDate != datum or position.energyCommunityId != gemeinschaft:
                raise ValueError("IMC liefert eine Position eines anderen Tages oder einer anderen EG")
            if position.status == "PROCESSED":
                bestaetigte_positionen.append(position)
            elif position.status not in ("CANCELLED", "REJECTED"):
                raise ValueError("IMC-Positionsstatus passt nicht zum abgeschlossenen Markt")
        if not bestaetigte_positionen:
            return IMCTagesabschluss(status="keine_position", lokal=lokal)
        (position,) = bestaetigte_positionen

        antwort = client.get(f"{marktpfad}/trades", params={
            "energyCommunityId": str(gemeinschaft), "positionId": str(position.id),
        })
        pruefe_antwort(antwort, {200}, "IMC")
        geschaefte = IMC_GESCHAEFTE.validate_json(antwort.content)
        pruefe_tagesgeschaefte(datum, position.seite, gemeinschaft, position.id, geschaefte)
        if sum(geschaeft.quantityKwh for geschaeft in geschaefte) > position.quantityKwh:
            raise ValueError("IMC handelt mehr als die Positionsmenge")
        return IMCTagesabschluss(status="abgeschlossen", lokal=lokal, position=position, geschaefte=geschaefte)


def schliesse_lokalen_testmarkt(datum: dt.date) -> None:
    if os.getenv("EG_PARTNER_TEST") != "1":
        raise HTTPException(403, "Abschluss ist nur für den lokalen Testmarkt verfügbar")
    with partner_client("IMC") as client:
        antwort = client.post(f"test/markets/{datum}/settle")
        if antwort.status_code == 409:
            raise HTTPException(409, "Für diesen Liefertag fehlt eine Position im lokalen Testmarkt")
        pruefe_antwort(antwort, {204}, "IMC")

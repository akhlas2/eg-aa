"""Lokale Testdienste mit AIT- und IMC-Vertragsantworten für EG-AA."""

import datetime as dt
import os
import secrets
from decimal import Decimal, ROUND_HALF_UP
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4, uuid5

import httpx
from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from partner import LOKALE_IMC_EG

app = FastAPI(title="EG-AA lokale Partner-Testdienste")
MANDANT = "eg-aa"
auftraege = {}
positionen = {}
abschluesse = {}
sperre = Lock()


class ForecastAnfrage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requestId: UUID
    communityId: str
    deliveryDay: dt.date


class PositionAnfrage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deliveryDate: dt.date
    type: Literal["OFFER", "DEMAND"]
    quantityKwh: float = Field(gt=0, le=1_000_000)


def erwarte_key(schluessel: str | None, variable: str):
    erwartet = os.environ[variable]
    if not secrets.compare_digest((schluessel or "").encode(), erwartet.encode()):
        raise HTTPException(401, "Ungültiger lokaler Testschlüssel")


@app.get("/healthz")
def health():
    return {"ok": True}


@app.post("/ait/v1/forecasts")
def forecast_anlegen(anfrage: ForecastAnfrage, response: Response, authorization: str | None = Header(None)):
    erwarte_key(authorization, "EG_TEST_AIT_BEARER")
    if anfrage.communityId != MANDANT:
        raise HTTPException(403, "Fremde Testgemeinschaft")
    with sperre:
        gespeichert = auftraege.get(anfrage.requestId)
        if gespeichert is not None:
            referenz, ergebnis = gespeichert
            if referenz != anfrage:
                raise HTTPException(409, "Auftragsnummer bereits vergeben")
            return ergebnis
    bis = anfrage.deliveryDay - dt.timedelta(days=2)
    with httpx.Client(timeout=10) as client:
        historie = client.get(
            os.environ["EG_TEST_EG_URL"] + "/ait/v1/tagessummen",
            params={"von": bis.isoformat(), "bis": bis.isoformat(), "liefertag": anfrage.deliveryDay.isoformat()},
            headers={"Authorization": os.environ["EG_TEST_EG_BEARER"]},
        )
    zeit = dt.datetime.now(dt.timezone.utc).isoformat()
    tage = historie.json().get("days") if historie.status_code == 200 else None
    daten = tage[0] if tage else None
    ergebnis = {
        **anfrage.model_dump(mode="json"),
        "status": "DONE" if daten else "FAILED",
        "receivedAt": zeit,
        "completedAt": zeit,
        "result": None,
        "error": None,
    }
    if daten:
        ergebnis["result"] = {
            "consumptionKwh": daten["consumptionKwh"],
            "productionKwh": daten["productionKwh"],
            "netKwh": daten["netKwh"],
            "dataUntil": daten["date"],
            "modelVersion": "lokaler-vertragstest-d2",
            "quality": {"backtestMaeNetKwh": None, "backtestDays": 0},
            "weatherSource": "fallback",
            "weatherFallback": True,
        }
    else:
        ergebnis["error"] = {"type": "urn:eg-aa:test:historie-fehlt", "title": "Testhistorie fehlt", "status": 422}
    with sperre:
        referenz, bestaetigt = auftraege.setdefault(anfrage.requestId, (anfrage, ergebnis))
    if referenz != anfrage:
        raise HTTPException(409, "Auftragsnummer bereits vergeben")
    if bestaetigt is not ergebnis:
        return bestaetigt
    status_url = f"/v1/forecasts/{anfrage.requestId}"
    response.status_code = 202
    response.headers["Location"] = status_url
    return {"requestId": anfrage.requestId, "status": "PENDING", "statusUrl": status_url}


@app.get("/ait/v1/forecasts/{nummer}")
def forecast_lesen(nummer: UUID, authorization: str | None = Header(None)):
    erwarte_key(authorization, "EG_TEST_AIT_BEARER")
    with sperre:
        gespeichert = auftraege.get(nummer)
    if gespeichert is None:
        raise HTTPException(404, "Testauftrag fehlt")
    return gespeichert[1]


@app.get("/imc/markets/{liefertag}")
def markt(liefertag: dt.date, x_api_key: str | None = Header(None)):
    erwarte_key(x_api_key, "EG_TEST_IMC_KEY")
    with sperre:
        abschluss = abschluesse.get(liefertag)
    if abschluss is not None:
        return {
            "deliveryDate": liefertag, "resolution": "DAY", "status": "SETTLED",
            "closesAt": abschluss["createdAt"], "settledAt": abschluss["createdAt"],
        }
    return {
        "deliveryDate": liefertag, "resolution": "DAY", "status": "OPEN",
        "closesAt": dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1),
    }


@app.post("/imc/positions", status_code=201)
def position_anlegen(
    position: PositionAnfrage, idempotency_key: UUID = Header(), x_api_key: str | None = Header(None),
):
    erwarte_key(x_api_key, "EG_TEST_IMC_KEY")
    with sperre:
        vorhanden = positionen.get(position.deliveryDate)
        if vorhanden:
            key, anfrage, bestaetigung = vorhanden
            if key != idempotency_key or anfrage != position:
                raise HTTPException(409, "Abweichende Position für denselben Liefertag")
            return bestaetigung
        zeit = dt.datetime.now(dt.timezone.utc)
        bestaetigung = {
            **position.model_dump(), "id": uuid4(), "energyCommunityId": LOKALE_IMC_EG,
            "intervalStart": None, "status": "OPEN", "createdAt": zeit, "updatedAt": zeit,
        }
        positionen[position.deliveryDate] = (idempotency_key, position, bestaetigung)
        return bestaetigung


@app.get("/imc/positions")
def positionen_lesen(
    deliveryDate: dt.date, energyCommunityId: UUID, x_api_key: str | None = Header(None),
):
    erwarte_key(x_api_key, "EG_TEST_IMC_KEY")
    if energyCommunityId != LOKALE_IMC_EG:
        raise HTTPException(403, "Fremde Testgemeinschaft")
    with sperre:
        gespeichert = positionen.get(deliveryDate)
        return [gespeichert[2]] if gespeichert else []


@app.post("/imc/test/markets/{liefertag}/settle", status_code=204)
def lokalen_markt_abschliessen(liefertag: dt.date, x_api_key: str | None = Header(None)):
    erwarte_key(x_api_key, "EG_TEST_IMC_KEY")
    with sperre:
        if liefertag in abschluesse:
            return Response(status_code=204)
        gespeichert = positionen.get(liefertag)
        if gespeichert is None:
            raise HTTPException(409, "Testposition fehlt")
        key, anfrage, bestaetigung = gespeichert
        zeit = dt.datetime.now(dt.timezone.utc)
        menge = Decimal(str(anfrage.quantityKwh))
        kauf = anfrage.type == "DEMAND"
        preis = Decimal("0.14") if kauf else Decimal("0.10")
        abschluesse[liefertag] = {
            "id": uuid5(bestaetigung["id"], "testabschluss"), "deliveryDate": liefertag,
            "intervalStart": None, "positionId": bestaetigung["id"], "energyCommunityId": LOKALE_IMC_EG,
            "direction": "PLATFORM_SELLS" if kauf else "PLATFORM_BUYS", "fromReserve": False,
            "quantityKwh": float(menge), "priceEurPerKwh": float(preis),
            "amountEur": float((menge * preis).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "createdAt": zeit,
        }
        positionen[liefertag] = (key, anfrage, {**bestaetigung, "status": "PROCESSED", "updatedAt": zeit})
    return Response(status_code=204)


@app.get("/imc/markets/{liefertag}/trades")
def geschaefte_lesen(
    liefertag: dt.date, energyCommunityId: UUID, positionId: UUID, x_api_key: str | None = Header(None),
):
    erwarte_key(x_api_key, "EG_TEST_IMC_KEY")
    if energyCommunityId != LOKALE_IMC_EG:
        raise HTTPException(403, "Fremde Testgemeinschaft")
    with sperre:
        abschluss = abschluesse.get(liefertag)
    if abschluss is None:
        raise HTTPException(409, "Testmarkt noch nicht abgeschlossen")
    return [abschluss] if abschluss["positionId"] == positionId else []

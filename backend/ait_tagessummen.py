"""Eigener EG-AA-Datenabruf für AIT, getrennt von Betreiber- und Benutzer-APIs."""

import datetime as dt
import logging
import os
import secrets
from decimal import Decimal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from data_quality import ZEITZONE, erwartete_intervalle
from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
from tagessummen_db import GESAMTERZEUGUNG, lade_register, register_pro_tag, register_vollstaendig

router = APIRouter(tags=["AIT · EG-AA"])
ait_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="AITTagessummen",
    description="Separater Schlüssel für AIT zum Lesen vollständiger historischer EG-Tagessummen.",
)
log = logging.getLogger(__name__)
REGISTER = {GESAMTVERBRAUCH, GESAMTERZEUGUNG, VERBRAUCH, ANGEBOT, UEBERSCHUSS}


class AITTag(BaseModel):
    date: dt.date
    hours: int
    consumptionKwh: float
    productionKwh: float
    selfCoverageKwh: float
    offeredKwh: float
    surplusKwh: float
    shortfallKwh: float
    netKwh: float


class AITHistorie(BaseModel):
    communityId: str
    timeZone: str
    fromDate: dt.date
    throughDate: dt.date
    dataUntil: dt.date | None
    omittedDayCount: int
    incompleteDates: list[dt.date]
    days: list[AITTag]


def ait_mandant(zugang: HTTPAuthorizationCredentials | None = Depends(ait_bearer)) -> str:
    """Der eigene AIT-Schlüssel gewährt Leserechte nur auf diesen Datensatz."""
    erwartet = os.getenv("EG_AIT_TAGESSUMMEN_KEY", "")
    mandant = os.getenv("OCTO_TENANT", "")
    if not erwartet or not mandant or erwartet == os.getenv("API_KEY"):
        raise HTTPException(status_code=503, detail="AIT-Datenfreigabe nicht konfiguriert")
    if zugang is None or not secrets.compare_digest(
        zugang.credentials.encode("utf-8"), erwartet.encode("utf-8")
    ):
        log.warning("AIT-Abruf ohne gültige Dienstberechtigung abgewiesen")
        raise HTTPException(
            status_code=401, detail="AIT-Dienstzugang erforderlich",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return mandant


def bilde_ait_aggregate(mandant: str, von: dt.date, bis: dt.date, zeilen) -> AITHistorie:
    tage = []
    unvollstaendig = []
    for datum, register in sorted(register_pro_tag(zeilen).items()):
        if not register_vollstaendig(register, REGISTER):
            unvollstaendig.append(datum)
            continue
        verbrauch: Decimal = register[GESAMTVERBRAUCH]["kwh"]
        deckung: Decimal = register[VERBRAUCH]["kwh"]
        ueberschuss: Decimal = register[UEBERSCHUSS]["kwh"]
        fehlmenge = verbrauch - deckung
        tage.append(AITTag(
            date=datum,
            hours=erwartete_intervalle(datum) // 4,
            consumptionKwh=verbrauch,
            productionKwh=register[GESAMTERZEUGUNG]["kwh"],
            selfCoverageKwh=deckung,
            offeredKwh=register[ANGEBOT]["kwh"],
            surplusKwh=ueberschuss,
            shortfallKwh=fehlmenge,
            netKwh=ueberschuss - fehlmenge,
        ))
    return AITHistorie(
        communityId=mandant,
        timeZone=str(ZEITZONE),
        fromDate=von,
        throughDate=bis,
        dataUntil=tage[-1].date if tage else None,
        omittedDayCount=(bis - von).days + 1 - len(tage),
        incompleteDates=unvollstaendig,
        days=tage,
    )


@router.get("/ait/v1/tagessummen", response_model=AITHistorie, summary="Historische EG-Tagessummen für AIT abrufen")
def ait_tagessummen(
    response: Response,
    von: dt.date,
    bis: dt.date,
    liefertag: dt.date | None = None,
    mandant: str = Depends(ait_mandant),
) -> AITHistorie:
    """Liefert vollständige historische EG-Summen, optional begrenzt auf D−2."""
    if von > bis or bis >= dt.date.max:
        raise HTTPException(status_code=422, detail="Ungültiger Zeitraum")
    if bis >= dt.datetime.now(ZEITZONE).date():
        raise HTTPException(status_code=422, detail="Der Zeitraum muss vor dem heutigen Liefertag enden")
    if liefertag is not None and (liefertag - bis).days < 2:
        raise HTTPException(status_code=422, detail="Prognosedaten müssen spätestens bei D−2 enden")
    try:
        zeilen = lade_register(mandant, von, bis)
    except (RuntimeError, psycopg.Error) as fehler:
        raise HTTPException(status_code=503, detail="EG-Tagessummen nicht verfügbar") from fehler
    response.headers["Cache-Control"] = "no-store"
    return bilde_ait_aggregate(mandant, von, bis, zeilen)

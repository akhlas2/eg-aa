"""Eigener EG-AA-Datenabruf für AIT, getrennt von Betreiber- und Benutzer-APIs."""

import datetime as dt
import logging
import os
import re
import secrets
from decimal import Decimal
from typing import Annotated

import jwt
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError
from pydantic import BaseModel

from auth import oidc_schluesselserver
from data_quality import ZEITZONE, erwartete_intervalle
from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
from tagesbilanz import VERTEILUNGS_TOLERANZ_KWH
from tagessummen_db import GESAMTERZEUGUNG, lade_register, register_pro_tag, register_vollstaendig

router = APIRouter(tags=["AIT · EG-AA"])
ait_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="AITTagessummen",
    bearerFormat="JWT",
    description="OctoMesh-Diensttoken für eg-aa-ait mit einer ausdrücklich für diese API festgelegten Audience.",
)
log = logging.getLogger(__name__)
REGISTER = {GESAMTVERBRAUCH, GESAMTERZEUGUNG, VERBRAUCH, ANGEBOT, UEBERSCHUSS}
ISSUER = "https://connect.machasing.com/"
JWKS = ISSUER + ".well-known/openid-configuration/jwks"
AIT_TENANT = "eg-aa"
AIT_CLIENT = "eg-aa-ait"
ALLGEMEINE_OCTO_SCOPES = {"openid", "profile", "email", "role", "offline_access", "octo_api", "octo_api.read_only"}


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


def lokaler_simulator(request: Request, token: str) -> bool:
    """Der bisherige Schlüssel gilt nur im ausdrücklich lokalen AIT-Testbetrieb."""
    erwartet = os.getenv("EG_AIT_TAGESSUMMEN_KEY", "")
    return (
        os.getenv("EG_PARTNER_TEST") == "1"
        and request.client is not None
        and request.client.host in {"127.0.0.1", "::1"}
        and request.url.hostname in {"localhost", "127.0.0.1", "::1"}
        and bool(erwartet)
        and erwartet != os.getenv("API_KEY")
        and secrets.compare_digest(token.encode(), erwartet.encode())
    )


def ungueltiges_token() -> HTTPException:
    return HTTPException(401, "Gültiges AIT-Diensttoken erforderlich", headers={
        "WWW-Authenticate": "Bearer", "Cache-Control": "no-store",
    })


def diensttoken_vorgaben() -> tuple[str, list[str]]:
    audience = os.getenv("EG_AIT_AUDIENCE", "")
    scope = os.getenv("EG_AIT_SCOPE", "")
    # Der konfigurierte Empfänger muss ausschließlich dieser Fach-API zugeordnet sein.
    if (
        not audience or any(zeichen.isspace() for zeichen in audience)
        or audience.startswith(ISSUER) or audience == ISSUER.rstrip("/")
        or audience in {AIT_TENANT, AIT_CLIENT, "eg-aa-api", "eg-aa-portal"}
        or audience in ALLGEMEINE_OCTO_SCOPES
        or (scope and (scope in ALLGEMEINE_OCTO_SCOPES or not re.fullmatch(r"[\x21\x23-\x5b\x5d-\x7e]+", scope)))
    ):
        raise HTTPException(503, "Empfängerbindung für AIT nicht konfiguriert", headers={
            "Cache-Control": "no-store",
        })
    return audience, [scope] if scope else []


def ait_mandant(
    request: Request,
    zugang: HTTPAuthorizationCredentials | None = Depends(ait_bearer),
) -> str:
    if os.getenv("OCTO_TENANT") != AIT_TENANT:
        raise HTTPException(status_code=503, detail="AIT-Datenfreigabe nicht konfiguriert")
    if zugang is None:
        raise ungueltiges_token()
    token = zugang.credentials
    if lokaler_simulator(request, token):
        return AIT_TENANT
    audience, scopes_erwartet = diensttoken_vorgaben()
    try:
        kopf = jwt.get_unverified_header(token)
        if (
            kopf.get("alg") != "RS256" or kopf.get("typ") != "at+jwt"
            or not isinstance(kopf.get("kid"), str) or not kopf["kid"]
        ):
            raise jwt.InvalidTokenError
        schluessel = oidc_schluesselserver(JWKS).get_signing_key(kopf["kid"])
        claims = jwt.decode(
            token, schluessel.key, algorithms=["RS256"], issuer=ISSUER, audience=audience,
            options={"require": ["iss", "aud", "exp", "tenant_id", "client_id"]},
        )
        if claims["aud"] not in (audience, [audience]):
            raise jwt.InvalidTokenError
    except PyJWKClientConnectionError:
        raise HTTPException(503, "Schlüssel des Identity-Dienstes nicht verfügbar") from None
    except (PyJWTError, TypeError, ValueError, RecursionError, OverflowError):
        raise ungueltiges_token() from None

    scopes = claims.get("scope", [])
    if isinstance(scopes, str):
        scopes = scopes.split()
    if (
        claims["tenant_id"] != AIT_TENANT or claims["client_id"] != AIT_CLIENT
        or scopes != scopes_erwartet or "sub" in claims or claims.get("role")
    ):
        log.warning("AIT-Abruf mit unberechtigter Dienstidentität abgewiesen")
        raise HTTPException(403, "Dienstidentität für diesen AIT-Abruf nicht berechtigt", headers={
            "Cache-Control": "no-store",
        })
    return AIT_TENANT


def bilde_ait_aggregate(mandant: str, von: dt.date, bis: dt.date, zeilen) -> AITHistorie:
    tage = []
    unvollstaendig = []
    for datum, register in sorted(register_pro_tag(zeilen).items()):
        if not register_vollstaendig(register, REGISTER) or not all(
            register[code]["kwh"].is_finite() and register[code]["kwh"] >= 0 for code in REGISTER
        ):
            unvollstaendig.append(datum)
            continue
        verbrauch: Decimal = register[GESAMTVERBRAUCH]["kwh"]
        deckung: Decimal = register[VERBRAUCH]["kwh"]
        ueberschuss: Decimal = register[UEBERSCHUSS]["kwh"]
        angebot: Decimal = register[ANGEBOT]["kwh"]
        if (
            deckung > verbrauch or ueberschuss > angebot
            or abs(deckung - (angebot - ueberschuss)) > VERTEILUNGS_TOLERANZ_KWH
        ):
            unvollstaendig.append(datum)
            continue
        fehlmenge = verbrauch - deckung
        tage.append(AITTag(
            date=datum,
            hours=erwartete_intervalle(datum) // 4,
            consumptionKwh=verbrauch,
            productionKwh=register[GESAMTERZEUGUNG]["kwh"],
            selfCoverageKwh=deckung,
            offeredKwh=angebot,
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


@router.get(
    "/ait/v1/tagessummen", response_model=AITHistorie,
    summary="Historische EG-Tagessummen für AIT abrufen",
    responses={
        401: {"description": "Diensttoken fehlt, ist ungültig oder hat eine falsche Audience"},
        403: {"description": "Mandant, Client, Tokenart oder Scope sind für AIT nicht berechtigt"},
        422: {"description": "Ungültige Datumsangaben, mehr als 731 Tage oder D−2-Grenze verletzt"},
        503: {"description": "Tagessummen, Empfänger-Konfiguration oder Identity-Schlüssel nicht verfügbar"},
    },
)
def ait_tagessummen(
    response: Response,
    von: Annotated[dt.date, Query(description="Erster Wiener Kalendertag, inklusive")],
    bis: Annotated[dt.date, Query(description="Letzter Wiener Kalendertag, inklusive")],
    liefertag: Annotated[dt.date, Query(description="Zieltag D der Prognose in Europe/Vienna")],
    mandant: str = Depends(ait_mandant),
) -> AITHistorie:
    """Liefert ausschließlich vollständige EG-Summen bis zum Stichtag D−2."""
    if von > bis or (bis - von).days >= 731:
        raise HTTPException(status_code=422, detail="Ungültiger Zeitraum")
    if bis >= dt.datetime.now(ZEITZONE).date():
        raise HTTPException(status_code=422, detail="Der Zeitraum muss vor dem heutigen Liefertag enden")
    if (liefertag - bis).days < 2:
        raise HTTPException(status_code=422, detail="Prognosedaten müssen spätestens bei D−2 enden")
    try:
        zeilen = lade_register(mandant, von, bis, nur_l1_l2=True)
    except (RuntimeError, psycopg.Error) as fehler:
        raise HTTPException(status_code=503, detail="EG-Tagessummen nicht verfügbar") from fehler
    response.headers["Cache-Control"] = "no-store"
    return bilde_ait_aggregate(mandant, von, bis, zeilen)

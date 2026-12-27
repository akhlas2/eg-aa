"""Persönliche OctoMesh-Anmeldung und serverseitige Portal-Sitzungen."""

import base64
import hashlib
import logging
import os
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from threading import Lock
from typing import TypeVar
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError

from auth import benutzer_mit_rolle, oidc_schluesselserver
from permissions import Benutzer


router = APIRouter(include_in_schema=False)
log = logging.getLogger(__name__)
ISSUER = "https://connect.machasing.com/"
ORIGINS = {"http://localhost:8000", "https://eg-aa-portal.machasing.com"}
CONFIG_KEYS = (
    "OIDC_CLIENT_ID", "OIDC_SECRET", "OIDC_ISSUER", "OIDC_TENANT", "OIDC_SCOPE",
    "OIDC_REDIRECT_URI", "OIDC_POST_LOGOUT_REDIRECT_URI",
)
LOGIN_TTL = 300
SESSION_TTL = 3600
MAX_EINTRAEGE = 1024
PRIVAT = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


@dataclass(frozen=True)
class Einstellungen:
    client: str
    tenant: str
    scope: str
    callback: str
    origin: str

    @property
    def secure(self) -> bool:
        return self.origin.startswith("https://")

    def cookie(self, name: str) -> str:
        return ("__Host-" if self.secure else "") + "eg_aa_" + name

    def richtiger_host(self, request: Request) -> bool:
        return request.url.netloc == urlsplit(self.origin).netloc


@dataclass(frozen=True)
class Anmeldung:
    state: str
    nonce: str
    verifier: str
    ende: float


@dataclass(frozen=True)
class Sitzung:
    benutzer: Benutzer
    name: str
    id_token: str | None
    ende: float
    kundenkonto: tuple[str, str] | None = None


ausstehend: OrderedDict[str, Anmeldung] = OrderedDict()
sitzungen: OrderedDict[str, Sitzung] = OrderedDict()
sperre = Lock()
Eintrag = TypeVar("Eintrag", Anmeldung, Sitzung)


def portal_eingerichtet() -> bool:
    return any(os.getenv(key) for key in CONFIG_KEYS)


def einstellungen() -> Einstellungen:
    client, secret, issuer, tenant, scope, callback, nach_logout = (
        os.getenv(key, "") for key in CONFIG_KEYS
    )
    origin = nach_logout.removesuffix("/")
    if (
        client != "eg-aa-portal" or not secret or issuer not in {ISSUER, ISSUER.rstrip("/")}
        or tenant != "eg-aa" or tenant != os.getenv("OCTO_TENANT")
        or set(scope.split()) != {"openid", "profile", "email", "role"}
        or origin not in ORIGINS or nach_logout != origin + "/" or callback != origin + "/callback/"
    ):
        raise HTTPException(503, "Portal-Anmeldung ist nicht vollständig konfiguriert", headers=PRIVAT)
    return Einstellungen(client, tenant, scope, callback, origin)


def speichern(daten: OrderedDict[str, Eintrag], key: str, wert: Eintrag) -> None:
    with sperre:
        jetzt = time.time()
        for abgelaufen in [k for k, eintrag in daten.items() if eintrag.ende <= jetzt]:
            daten.pop(abgelaufen)
        if len(daten) >= MAX_EINTRAEGE:
            daten.popitem(last=False)
        daten[key] = wert


def kundenlogin_aktiv(request: Request) -> bool:
    """Getrennte Freigaben für Loopback und das HTTPS-Portal hinter dem FH-Ingress."""
    from dashboard_demo import dashboard_loopback
    if os.getenv("EG_KUNDENLOGIN") == "fh":
        return (
            os.getenv("DASHBOARD_DEV_MODE") == "0" and os.getenv("EG_PARTNER_TEST") == "0"
            and os.getenv("OIDC_POST_LOGOUT_REDIRECT_URI") == "https://eg-aa-portal.machasing.com/"
            and os.getenv("EG_POSTGRES_HOST") == "eg-aa-postgres"
            and os.getenv("EG_POSTGRES_PORT") == "5432"
            and request.url.netloc == "eg-aa-portal.machasing.com"
            and request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
            and "authorization" not in request.headers and "x-api-key" not in request.headers
        )
    return (
        os.getenv("EG_KUNDENLOGIN") == "1"
        and os.getenv("DASHBOARD_DEV_MODE") != "1"
        and os.getenv("OIDC_POST_LOGOUT_REDIRECT_URI") == "http://localhost:8000/"
        and os.getenv("EG_POSTGRES_HOST", "127.0.0.1") == "127.0.0.1"
        and os.getenv("EG_POSTGRES_PORT", "55432") == "55432"
        and request.url.netloc == "localhost:8000"
        and dashboard_loopback(request)
    )


def aktuelle_sitzung(request: Request, cfg: Einstellungen) -> Sitzung | None:
    if not cfg.richtiger_host(request):
        return None
    key = request.cookies.get(cfg.cookie("portal"), "")
    with sperre:
        sitzung = sitzungen.get(key)
        if sitzung and sitzung.kundenkonto and not kundenlogin_aktiv(request):
            return None
        if sitzung and sitzung.ende <= time.time():
            sitzungen.pop(key)
            return None
        return sitzung


def portal_benutzer(request: Request) -> Benutzer | None:
    if not any(request.cookies.get(key) for key in ("eg_aa_portal", "__Host-eg_aa_portal")):
        return None
    if not portal_eingerichtet():
        return None
    sitzung = aktuelle_sitzung(request, einstellungen())
    return sitzung.benutzer if sitzung else None


def fehler(status: int, detail: str) -> HTTPException:
    return HTTPException(status, detail, headers=PRIVAT)


def json_objekt(response: httpx.Response) -> dict:
    response.raise_for_status()
    daten = response.json()
    if not isinstance(daten, dict):
        raise ValueError("OIDC-Antwort ist kein Objekt")
    return daten


@lru_cache(maxsize=1)
def discovery() -> dict:
    with httpx.Client(timeout=8, trust_env=False) as http:
        daten = json_objekt(http.get(ISSUER + ".well-known/openid-configuration"))
    if daten.get("issuer") != ISSUER:
        raise ValueError("Falscher OIDC-Aussteller")
    for feld in ("authorization_endpoint", "token_endpoint", "userinfo_endpoint", "jwks_uri", "end_session_endpoint"):
        url = urlsplit(daten[feld])
        if url.scheme != "https" or url.netloc != "connect.machasing.com" or not url.path or url.query or url.fragment:
            raise ValueError("Unerwarteter OIDC-Endpunkt")
    return daten


def b64sha256(wert: str, *, halblaenge: bool = False) -> str:
    digest = hashlib.sha256(wert.encode()).digest()
    return base64.urlsafe_b64encode(digest[:16] if halblaenge else digest).rstrip(b"=").decode()


def gleich(erhalten: object, erwartet: str) -> bool:
    return isinstance(erhalten, str) and secrets.compare_digest(erhalten.encode(), erwartet.encode())


def cookie_setzen(response: Response, cfg: Einstellungen, name: str, wert: str, dauer: int) -> None:
    response.set_cookie(cfg.cookie(name), wert, max_age=dauer, httponly=True, secure=cfg.secure, samesite="lax")


def cookie_loeschen(response: Response, cfg: Einstellungen, name: str) -> None:
    response.delete_cookie(cfg.cookie(name), httponly=True, secure=cfg.secure, samesite="lax")


@router.get("/")
def startseite():
    return RedirectResponse("/dashboard", status_code=303, headers=PRIVAT)


@router.get("/auth/session")
def sitzungsstatus(request: Request, response: Response):
    response.headers.update(PRIVAT)
    if not portal_eingerichtet():
        return {"aktiv": False}
    cfg = einstellungen()
    sitzung = aktuelle_sitzung(request, cfg)
    return {
        "rest_ms": max(0, int((sitzung.ende - time.time()) * 1000)) if sitzung else 0,
        "kundenlogin": kundenlogin_aktiv(request),
        "kundenkonto": bool(sitzung and sitzung.kundenkonto),
        "aktiv": True, "anmelden": cfg.origin + "/auth/login",
        "rolle": sitzung.benutzer.rolle if sitzung else None,
        "name": sitzung.name if sitzung else None,
        "lokaler_testmarkt": cfg.origin == "http://localhost:8000" and os.getenv("EG_PARTNER_TEST") == "1",
    }


@router.get("/auth/login")
def login(request: Request):
    cfg = einstellungen()
    if not cfg.richtiger_host(request):
        return RedirectResponse(cfg.origin + "/auth/login", status_code=303, headers=PRIVAT)
    try:
        authorize = discovery()["authorization_endpoint"]
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise fehler(503, "OctoMesh-Anmeldung derzeit nicht erreichbar") from None
    key = secrets.token_urlsafe(32)
    flow = Anmeldung(secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(48), time.time() + LOGIN_TTL)
    with sperre:
        ausstehend.pop(request.cookies.get(cfg.cookie("login"), ""), None)
    speichern(ausstehend, key, flow)
    parameter = {
        "client_id": cfg.client, "response_type": "code", "scope": cfg.scope,
        "redirect_uri": cfg.callback, "acr_values": f"tenant:{cfg.tenant}",
        "state": flow.state, "nonce": flow.nonce,
        "code_challenge": b64sha256(flow.verifier), "code_challenge_method": "S256",
    }
    antwort = RedirectResponse(authorize + "?" + urlencode(parameter), status_code=303, headers=PRIVAT)
    cookie_setzen(antwort, cfg, "login", key, LOGIN_TTL)
    return antwort


def identitaet_pruefen(http: httpx.Client, cfg: Einstellungen, meta: dict, flow: Anmeldung, tokens: dict) -> Sitzung:
    id_token = tokens["id_token"]
    kopf = jwt.get_unverified_header(id_token)
    if kopf.get("alg") != "RS256" or not isinstance(kopf.get("kid"), str) or not kopf["kid"]:
        raise jwt.InvalidTokenError
    key = oidc_schluesselserver(meta["jwks_uri"]).get_signing_key(kopf["kid"]).key
    claims = jwt.decode(
        id_token, key, algorithms=["RS256"], issuer=ISSUER, audience=cfg.client,
        options={"require": ["iss", "aud", "exp", "iat", "sub", "nonce"]},
    )
    if claims["aud"] not in (cfg.client, [cfg.client]) or claims.get("azp", cfg.client) != cfg.client:
        raise jwt.InvalidTokenError
    if not claims["sub"] or not gleich(claims["nonce"], flow.nonce):
        raise jwt.InvalidTokenError

    access = tokens.get("access_token")
    if "at_hash" in claims:
        if not isinstance(access, str) or not gleich(claims["at_hash"], b64sha256(access, halblaenge=True)):
            raise jwt.InvalidTokenError
    if claims.get("tenant_id", cfg.tenant) != cfg.tenant:
        raise fehler(403, "Zugriff verweigert")
    infos = {}
    if not claims.get("role") or not claims.get("name"):
        if not isinstance(access, str) or not access or str(tokens.get("token_type", "")).lower() != "bearer":
            raise jwt.InvalidTokenError
        infos = json_objekt(http.get(meta["userinfo_endpoint"], headers={"Authorization": f"Bearer {access}"}))
        if not gleich(infos.get("sub"), claims["sub"]):
            raise jwt.InvalidTokenError
        if infos.get("tenant_id", cfg.tenant) != cfg.tenant:
            raise fehler(403, "Zugriff verweigert")

    # Der Client ist im EG-AA-Mandanten registriert. Fehlt tenant_id im ID-Token,
    # bindet der Code-Tausch mit dessen Secret und acr_values die Anmeldung an eg-aa.
    benutzer = benutzer_mit_rolle(
        claims["sub"], cfg.tenant, claims.get("role") or infos.get("role"),
        "EnergyCommunityManagement", "EnergyCommunityReporting",
    )
    name = claims.get("name") or infos.get("name")
    return Sitzung(benutzer, name[:200] if isinstance(name, str) else "", id_token, min(claims["exp"], time.time() + SESSION_TTL))


@router.get("/callback/")
def callback(request: Request):
    cfg = einstellungen()
    if not cfg.richtiger_host(request):
        raise fehler(400, "Ungültige Callback-Adresse")
    with sperre:
        flow = ausstehend.pop(request.cookies.get(cfg.cookie("login"), ""), None)
    query = request.query_params
    if (
        flow is None or flow.ende <= time.time() or query.get("error")
        or len(query.getlist("state")) != 1 or not gleich(query.get("state"), flow.state)
        or len(query.getlist("code")) != 1 or not query.get("code")
        or query.get("iss", ISSUER) != ISSUER
    ):
        raise fehler(400, "Anmeldung nicht bestätigt. Bitte erneut anmelden.")
    try:
        meta = discovery()
        with httpx.Client(timeout=12, trust_env=False) as http:
            tokens = json_objekt(http.post(meta["token_endpoint"], data={
                "grant_type": "authorization_code", "code": query["code"],
                "client_id": cfg.client, "client_secret": os.environ["OIDC_SECRET"],
                "redirect_uri": cfg.callback, "code_verifier": flow.verifier,
                "acr_values": f"tenant:{cfg.tenant}",
            }))
            sitzung = identitaet_pruefen(http, cfg, meta, flow, tokens)
    except (httpx.RequestError, PyJWKClientConnectionError):
        raise fehler(503, "OctoMesh-Anmeldung derzeit nicht erreichbar") from None
    except (httpx.HTTPStatusError, PyJWTError, KeyError, TypeError, ValueError, OverflowError):
        raise fehler(401, "OctoMesh-Anmeldung konnte nicht bestätigt werden") from None
    with sperre:
        sitzungen.pop(request.cookies.get(cfg.cookie("portal"), ""), None)
    key = secrets.token_urlsafe(32)
    speichern(sitzungen, key, sitzung)
    antwort = RedirectResponse("/dashboard", status_code=303, headers=PRIVAT)
    cookie_setzen(antwort, cfg, "portal", key, max(0, int(sitzung.ende - time.time())))
    cookie_loeschen(antwort, cfg, "login")
    log.info("Portal-Anmeldung erfolgreich (Rolle: %s)", sitzung.benutzer.rolle.value)
    return antwort


@router.post("/auth/logout")
def logout(request: Request):
    cfg = einstellungen()
    if not cfg.richtiger_host(request) or request.headers.get("origin") != cfg.origin:
        raise fehler(403, "Ungültiger Ursprung der Abmeldung")
    with sperre:
        sitzung = sitzungen.pop(request.cookies.get(cfg.cookie("portal"), ""), None)
        ausstehend.pop(request.cookies.get(cfg.cookie("login"), ""), None)
    antwort = RedirectResponse("/", status_code=303, headers=PRIVAT)
    if sitzung and sitzung.id_token and sitzung.ende > time.time():
        try:
            # OctoMesh wählt den Mandanten vor der Auswertung des POST-Formulars.
            ziel = discovery()["end_session_endpoint"] + "?" + urlencode({"acr_values": f"tenant:{cfg.tenant}"})
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            ziel = None
        if ziel:
            nonce = secrets.token_urlsafe(24)
            antwort = HTMLResponse(
                f'<!doctype html><html lang="de"><meta charset="utf-8"><title>Abmelden</title>'
                f'<form method="post" action="{escape(ziel)}">'
                f'<input type="hidden" name="client_id" value="{escape(cfg.client)}">'
                f'<input type="hidden" name="id_token_hint" value="{escape(sitzung.id_token)}">'
                f'<input type="hidden" name="post_logout_redirect_uri" value="{escape(cfg.origin)}/">'
                '<button type="submit">Bei OctoMesh abmelden</button></form>'
                f'<script nonce="{nonce}">document.forms[0].submit();</script></html>',
                headers={**PRIVAT, "Content-Security-Policy":
                         f"default-src 'none'; script-src 'nonce-{nonce}'; "
                         f"form-action {ISSUER} {cfg.origin}; base-uri 'none'; frame-ancestors 'none'"},
            )
    cookie_loeschen(antwort, cfg, "portal")
    cookie_loeschen(antwort, cfg, "login")
    return antwort


class CallbackOhneParameter(logging.Filter):
    """Der Browsercode gehört nicht in das Uvicorn-Zugriffsprotokoll."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, pfad, version, status = record.args
            if isinstance(pfad, str) and pfad.partition("?")[0] in {"/callback", "/callback/"}:
                record.args = (client, method, pfad.partition("?")[0], version, status)
        return True

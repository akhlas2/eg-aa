
"""Authentifizierung für Benutzer und technische API-Clients von EG-AA."""

import json
import os
import secrets
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError

from permissions import Benutzer, Rolle


bearer = HTTPBearer(
    auto_error=False,
    scheme_name="EGAAUserToken",
    bearerFormat="JWT",
    description="Persönliches EG-AA-Zugriffstoken vom registrierten OIDC-Client.",
)
service_key = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
    scheme_name="EGAAApiKey",
    description="Technischer EG-AA-Schlüssel (API_KEY in der lokalen .env).",
)


@lru_cache(maxsize=1)
def oidc_schluesselserver(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, timeout=5)


def mitgliedszaehlpunkte(benutzer_id: str) -> set[str]:
    datei = os.getenv("EG_OIDC_MITGLIEDER_DATEI")
    if not datei:
        return set()
    try:
        zuordnung = json.loads(Path(datei).read_text(encoding="utf-8"))
        if not isinstance(zuordnung, dict):
            raise ValueError
        punkte = zuordnung.get(benutzer_id, [])
        if not isinstance(punkte, list) or not all(isinstance(p, str) and p for p in punkte):
            raise ValueError
    except (OSError, ValueError, RecursionError) as fehler:
        raise HTTPException(status_code=503, detail="Zählpunktzuordnung nicht verfügbar") from fehler
    return set(punkte)


def benutzer_mit_rolle(
    benutzer_id: str, mandant: str, rollen: object, adminrolle: str, mitgliedsrolle: str
) -> Benutzer:
    if isinstance(rollen, str):
        rollen = [rollen]
    if isinstance(rollen, list) and all(isinstance(rolle, str) for rolle in rollen):
        if adminrolle in rollen:
            return Benutzer(benutzer_id, Rolle.ADMIN, set(), mandant)
        if mitgliedsrolle in rollen:
            return Benutzer(benutzer_id, Rolle.MITGLIED, mitgliedszaehlpunkte(benutzer_id), mandant)
    raise HTTPException(status_code=403, detail="Zugriff verweigert")


def authentifiziere_benutzer(
    zugang: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Benutzer | None:
    if zugang is None:
        return None

    issuer = os.getenv("EG_OIDC_ISSUER", "")
    jwks_url = os.getenv("EG_OIDC_JWKS_URL", "")
    audience = os.getenv("EG_OIDC_AUDIENCE", "")
    client_id = os.getenv("EG_OIDC_CLIENT_ID", "")
    adminrolle = os.getenv("EG_OIDC_ADMIN_ROLLE", "")
    mitgliedsrolle = os.getenv("EG_OIDC_MITGLIED_ROLLE", "")
    if not any((issuer, jwks_url, audience, client_id, adminrolle, mitgliedsrolle)):
        return None
    try:
        sichere_urls = all(
            url.scheme == "https" and url.hostname and not url.username and not url.password
            for url in map(urlsplit, (issuer, jwks_url))
        )
    except ValueError:
        sichere_urls = False
    if (
        not all((issuer, jwks_url, audience, client_id, adminrolle, mitgliedsrolle))
        or audience == client_id
        or adminrolle == mitgliedsrolle
        or not sichere_urls
    ):
        raise HTTPException(status_code=503, detail="Benutzeranmeldung nicht verfügbar")

    try:
        kopf = jwt.get_unverified_header(zugang.credentials)
        if kopf.get("alg") != "RS256" or not isinstance(kopf.get("kid"), str) or not kopf["kid"]:
            raise jwt.InvalidTokenError
        schluessel = oidc_schluesselserver(jwks_url).get_signing_key(kopf["kid"])
        claims = jwt.decode(
            zugang.credentials,
            schluessel.key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iss", "aud", "sub", "tenant_id", "client_id"]},
        )
        if claims["client_id"] != client_id or not claims["sub"] or not isinstance(claims["tenant_id"], str):
            raise jwt.InvalidTokenError
    except PyJWKClientConnectionError as fehler:
        raise HTTPException(status_code=503, detail="Benutzeranmeldung nicht verfügbar") from fehler
    except (PyJWTError, TypeError, ValueError, RecursionError) as fehler:
        raise HTTPException(
            status_code=401,
            detail="Ungültiges Benutzer-Token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from fehler

    mandant = claims["tenant_id"]
    if not mandant or mandant != os.getenv("OCTO_TENANT"):
        raise HTTPException(status_code=403, detail="Zugriff verweigert")

    return benutzer_mit_rolle(claims["sub"], mandant, claims.get("role"), adminrolle, mitgliedsrolle)


def authentifiziere_service(
    x_api_key: str | None = Depends(service_key),
) -> str:
    """Prüft den technischen API-Key.

    Ein gültiger Schlüssel identifiziert den API-Client,
    aber keinen individuellen Benutzer.
    """

    erwarteter_key = os.environ.get("API_KEY", "")

    if (
        not erwarteter_key
        or not x_api_key
        or not secrets.compare_digest(
            x_api_key,
            erwarteter_key,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="X-API-Key fehlt oder ist falsch",
        )

    return "eg-aa-service"

"""Sitzungen für den Rollenvergleich auf dem lokalen EG-AA-Dashboard."""

import os
import secrets

from fastapi import HTTPException, Request, Response

from permissions import Benutzer, Rolle


DEMO_COOKIE = "eg_aa_demo"
DEMO_SITZUNGEN = {rolle: secrets.token_urlsafe(32) for rolle in Rolle}


def dashboard_loopback(request: Request) -> bool:
    return (
        request.client is not None
        and request.client.host in ("127.0.0.1", "::1")
        and request.url.hostname in ("localhost", "127.0.0.1", "::1")
        and "authorization" not in request.headers
        and "x-api-key" not in request.headers
    )


def lokales_dashboard(request: Request) -> bool:
    return os.getenv("DASHBOARD_DEV_MODE") == "1" and dashboard_loopback(request)


def demo_zaehlpunkt() -> str:
    return os.getenv("EG_DASHBOARD_DEMO_ZAEHLPUNKT", "").strip()


def demo_rolle(request: Request) -> Rolle | None:
    sitzung = request.cookies.get(DEMO_COOKIE)
    return next((rolle for rolle, token in DEMO_SITZUNGEN.items() if token == sitzung), None)


def setze_demo_sitzung(response: Response, rolle: Rolle) -> None:
    response.set_cookie(DEMO_COOKIE, DEMO_SITZUNGEN[rolle], httponly=True, samesite="strict")


def demo_benutzer(request: Request, mandant: str) -> Benutzer | None:
    if not lokales_dashboard(request) or DEMO_COOKIE not in request.cookies:
        return None
    rolle = demo_rolle(request)
    if rolle is None:
        raise HTTPException(401, "Demo-Sitzung abgelaufen. Bitte eine Ansicht neu wählen.")
    zaehlpunkt = demo_zaehlpunkt() if rolle == Rolle.MITGLIED else ""
    return Benutzer(f"dashboard-demo-{rolle.value}", rolle, {zaehlpunkt} if zaehlpunkt else set(), mandant)

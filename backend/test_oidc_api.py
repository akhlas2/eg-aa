"""Signierte Testtokens über die regulären HTTP-Routen prüfen."""

import time
from unittest.mock import Mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

import main
from auth import oidc_schluesselserver


ISSUER = "https://identity.example.test"
GESAMT = "/eg/benutzer/datenqualitaet/gesamt?datum=2026-10-24"
ANKER = "/eg/benutzer/datenqualitaet"


@pytest.fixture(scope="module")
def privater_schluessel():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def oidc(monkeypatch, privater_schluessel, tmp_path):
    jwks_url = ISSUER + "/keys"
    datei = tmp_path / "zaehlpunkte.json"
    datei.write_text('{"person-1": ["z1"]}', encoding="utf-8")
    for name, wert in {
        "OCTO_TENANT": "eg-aa",
        "EG_OIDC_ISSUER": ISSUER,
        "EG_OIDC_JWKS_URL": jwks_url,
        "EG_OIDC_AUDIENCE": "eg-aa-api",
        "EG_OIDC_CLIENT_ID": "eg-aa-web",
        "EG_OIDC_ADMIN_ROLLE": "EgAdmin",
        "EG_OIDC_MITGLIED_ROLLE": "EgMitglied",
        "EG_OIDC_MITGLIEDER_DATEI": str(datei),
    }.items():
        monkeypatch.setenv(name, wert)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "pruefe_eg_datenqualitaet", Mock(return_value={}))
    monkeypatch.setattr(main, "lade_messdaten_anker", Mock(return_value=[
        {"rtId": "a1", "parent": {"items": [{"rtId": "z1"}]}},
        {"rtId": "a2", "parent": {"items": [{"rtId": "z2"}]}},
    ]))
    monkeypatch.setattr(main, "lade_zeitstempel", Mock(return_value=[]))
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(privater_schluessel.public_key(), as_dict=True)
    oidc_schluesselserver.cache_clear()
    monkeypatch.setattr(
        oidc_schluesselserver(jwks_url), "fetch_data", lambda: {"keys": [{**jwk, "kid": "test-key"}]}
    )

    def token(**aenderungen):
        claims = {
            "iss": ISSUER,
            "aud": "eg-aa-api",
            "exp": int(time.time()) + 120,
            "sub": "person-1",
            "tenant_id": "eg-aa",
            "client_id": "eg-aa-web",
            "role": ["EgAdmin"],
            **aenderungen,
        }
        return jwt.encode(claims, privater_schluessel, algorithm="RS256", headers={"kid": "test-key"})

    with TestClient(main.app) as client:
        yield client, token
    oidc_schluesselserver.cache_clear()


@pytest.mark.parametrize("aenderungen,status", [
    ({}, 200),
    ({"exp": 1}, 401),
    ({"nbf": 4102444800}, 401),
    ({"aud": "eg-aa-web"}, 401),
    ({"iss": "https://anderer-aussteller.example.test"}, 401),
    ({"client_id": "dienst-client"}, 401),
    ({"sub": ""}, 401),
    ({"tenant_id": "fremde-eg"}, 403),
    ({"role": ["EgMitglied"]}, 403),
    ({"role": "unbekannt"}, 403),
])
def test_signierter_zugriff(oidc, aenderungen, status):
    client, token = oidc
    antwort = client.get(GESAMT, headers={"Authorization": f"Bearer {token(**aenderungen)}"})
    assert antwort.status_code == status
    if status != 200:
        main.pruefe_eg_datenqualitaet.assert_not_called()


def test_signatur_aus_fremdem_schluessel_abgewiesen(oidc):
    client, token = oidc
    fremder_schluessel = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims = jwt.decode(token(), options={"verify_signature": False})
    ungueltig = jwt.encode(claims, fremder_schluessel, algorithm="RS256", headers={"kid": "test-key"})
    assert client.get(GESAMT, headers={"Authorization": f"Bearer {ungueltig}"}).status_code == 401
    main.pruefe_eg_datenqualitaet.assert_not_called()


def test_mitgliedsrechte_kommen_aus_serverdatei(oidc):
    client, token = oidc
    headers = {"Authorization": f"Bearer {token(role='EgMitglied', erlaubte_zaehlpunkte=['z2'])}"}
    abfrage = {"datum": "2026-10-24", "anker_id": "a1"}
    assert client.get(ANKER, params=abfrage, headers=headers).status_code == 405
    antwort = client.post(ANKER, json=abfrage, headers=headers)
    assert antwort.status_code == 200
    assert antwort.headers["Cache-Control"] == "no-store"
    assert client.post(ANKER, json={**abfrage, "anker_id": "a2"}, headers=headers).status_code == 403
    main.lade_zeitstempel.assert_called_once()


def test_unvollstaendige_konfiguration(oidc, monkeypatch):
    client, token = oidc
    monkeypatch.delenv("EG_OIDC_JWKS_URL")
    assert client.get(GESAMT, headers={"Authorization": f"Bearer {token()}"}).status_code == 503
    main.pruefe_eg_datenqualitaet.assert_not_called()

import datetime as dt
import time
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from ait_tagessummen import ANGEBOT, GESAMTERZEUGUNG, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
import ait_tagessummen
import main


URL = "/ait/v1/tagessummen?von=2026-10-24&bis=2026-10-26"
ZIELTAG = "&liefertag=2026-10-28"
LOKALER_HEADER = {"Authorization": "Bearer ait-test"}
TEST_AUDIENCE = "eg-aa-ait-testapi"
TEST_SCOPE = "eg-aa-ait-testapi.read"


@pytest.fixture(scope="module")
def schluessel():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def diensttoken(monkeypatch, schluessel):
    def schluesselserver(url):
        assert url == ait_tagessummen.JWKS
        return SimpleNamespace(get_signing_key=lambda kid: SimpleNamespace(key=schluessel.public_key()))

    monkeypatch.setattr(ait_tagessummen, "oidc_schluesselserver", schluesselserver)

    def ausstellen(*, aendern=None, weglassen=(), typ="at+jwt"):
        claims = {
            "iss": ait_tagessummen.ISSUER,
            "aud": TEST_AUDIENCE,
            "exp": int(time.time()) + 600,
            "tenant_id": "eg-aa",
            "client_id": "eg-aa-ait",
            "scope": [TEST_SCOPE],
        }
        claims.update(aendern or {})
        for key in weglassen:
            claims.pop(key)
        token = jwt.encode(claims, schluessel, algorithm="RS256", headers={"kid": "test-key", "typ": typ})
        return {"Authorization": "Bearer " + token}

    return ausstellen


@pytest.fixture
def ait_daten(monkeypatch):
    monkeypatch.setenv("OCTO_TENANT", "eg-aa")
    monkeypatch.setenv("EG_AIT_TAGESSUMMEN_KEY", "ait-test")
    monkeypatch.setenv("EG_AIT_AUDIENCE", TEST_AUDIENCE)
    monkeypatch.setenv("EG_AIT_SCOPE", TEST_SCOPE)
    monkeypatch.setenv("API_KEY", "betreiber-test")
    monkeypatch.setenv("EG_PARTNER_TEST", "0")
    monkeypatch.setattr(main, "API_KEY", "betreiber-test")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    zeilen = [
        (dt.date(2026, 10, 25), code, Decimal(kwh), 0, True)
        for code, kwh in (
            (GESAMTVERBRAUCH, 100), (GESAMTERZEUGUNG, 70), (VERBRAUCH, 60),
            (ANGEBOT, 65), (UEBERSCHUSS, 5),
        )
    ]
    zeilen.append((dt.date(2026, 10, 26), VERBRAUCH, Decimal(20), 1, True))
    abfrage = Mock(return_value=zeilen)
    monkeypatch.setattr(ait_tagessummen, "lade_register", abfrage)
    return abfrage


def test_ait_liefert_nur_eg_aggregate_und_markiert_luecken(client, ait_daten, diensttoken):
    antwort = client.get(URL + ZIELTAG, headers=diensttoken())
    assert antwort.status_code == 200
    assert antwort.headers["Cache-Control"] == "no-store"
    daten = antwort.json()
    assert daten["communityId"] == "eg-aa"
    assert daten["timeZone"] == "Europe/Vienna"
    assert daten["dataUntil"] == "2026-10-25"
    assert daten["omittedDayCount"] == 2
    assert daten["incompleteDates"] == ["2026-10-26"]
    assert daten["days"] == [{
        "date": "2026-10-25", "hours": 25, "consumptionKwh": 100.0,
        "productionKwh": 70.0, "selfCoverageKwh": 60.0, "offeredKwh": 65.0,
        "surplusKwh": 5.0, "shortfallKwh": 40.0, "netKwh": -35.0,
    }]
    ait_daten.assert_called_once_with(
        "eg-aa", dt.date(2026, 10, 24), dt.date(2026, 10, 26), nur_l1_l2=True,
    )


@pytest.fixture
def client():
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        yield http


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer falsch"}, {"X-API-Key": "betreiber-test"}, LOKALER_HEADER])
def test_fremde_oder_fehlende_berechtigung_wird_vor_db_abgewiesen(client, ait_daten, headers):
    assert client.get(URL + ZIELTAG, headers=headers).status_code == 401
    ait_daten.assert_not_called()


def test_ait_token_gilt_nur_fuer_aggregate(client, ait_daten, diensttoken):
    headers = diensttoken()
    assert client.get("/eg/tagessummen?datum=2026-10-24", headers=headers).status_code == 401
    assert client.get("/dashboard/api/grundabrechnung?datum=2026-10-24", headers=headers).status_code == 404
    ait_daten.assert_not_called()


def test_prognose_stichtag_ist_pflicht_und_stoppt_zu_neue_daten(client, ait_daten, diensttoken):
    headers = diensttoken()
    assert client.get(URL, headers=headers).status_code == 422
    assert client.get(URL + "&liefertag=2026-10-27", headers=headers).status_code == 422
    assert client.get(
        "/ait/v1/tagessummen?von=2023-01-01&bis=2026-10-26&liefertag=2026-10-28", headers=headers,
    ).status_code == 422
    ait_daten.assert_not_called()
    assert client.get(URL + ZIELTAG, headers=headers).status_code == 200
    ait_daten.assert_called_once()


@pytest.mark.parametrize(("werte", "status"), [
    ({"weglassen": ("aud", "scope")}, 401),
    ({"weglassen": ("aud",), "aendern": {"scope": ["openid", "profile", "email", "role"]}}, 401),
    ({"aendern": {"aud": "octo_api"}}, 401),
    ({"aendern": {"aud": [TEST_AUDIENCE, "octo_api"]}}, 401),
    ({"aendern": {"iss": "https://falsch.example/"}}, 401),
    ({"aendern": {"exp": 1}}, 401),
    ({"typ": "JWT"}, 401),
    ({"aendern": {"client_id": "eg-aa-api"}}, 403),
    ({"aendern": {"tenant_id": "eg-fremd"}}, 403),
    ({"aendern": {"scope": [TEST_SCOPE, "octo_api.read_only"]}}, 403),
    ({"aendern": {"role": ["StreamDataReader"]}}, 403),
    ({"aendern": {"sub": "echter-benutzer"}}, 403),
])
def test_jwt_grenzen(client, ait_daten, diensttoken, werte, status):
    assert client.get(URL + ZIELTAG, headers=diensttoken(**werte)).status_code == status
    ait_daten.assert_not_called()


def test_fremde_signatur(client, ait_daten, diensttoken):
    header = diensttoken()
    wert = header["Authorization"]
    anfang, signatur = wert.rsplit(".", 1)
    header["Authorization"] = anfang + "." + ("B" if signatur.startswith("A") else "A") + signatur[1:]
    assert client.get(URL + ZIELTAG, headers=header).status_code == 401
    ait_daten.assert_not_called()


@pytest.mark.parametrize("audience", [
    None, "https://connect.machasing.com/resources", "octo_api", "eg-aa-portal", "eg-aa-api", "eg-aa-ait",
])
def test_ungeeignete_audience_konfiguration_bleibt_gesperrt(client, ait_daten, diensttoken, monkeypatch, audience):
    if audience is None:
        monkeypatch.delenv("EG_AIT_AUDIENCE")
    else:
        monkeypatch.setenv("EG_AIT_AUDIENCE", audience)
    assert client.get(URL + ZIELTAG, headers=diensttoken(aendern={"aud": audience or TEST_AUDIENCE})).status_code == 503
    ait_daten.assert_not_called()


@pytest.mark.parametrize("scope", ["openid", "octo_api.read_only", "tagessummen.read profile"])
def test_ungeeigneter_scope_in_konfiguration_bleibt_gesperrt(client, ait_daten, diensttoken, monkeypatch, scope):
    monkeypatch.setenv("EG_AIT_SCOPE", scope)
    assert client.get(URL + ZIELTAG, headers=diensttoken(aendern={"scope": [scope]})).status_code == 503
    ait_daten.assert_not_called()


@pytest.mark.parametrize("audience", ["https://eg-aa-backend.machasing.com/ait/v1/tagessummen", "ait-historie-eg-aa"])
def test_gebundener_dienstzugang_kommt_ohne_scope_aus(client, ait_daten, diensttoken, monkeypatch, audience):
    monkeypatch.setenv("EG_AIT_AUDIENCE", audience)
    monkeypatch.delenv("EG_AIT_SCOPE")
    claims = {"aud": audience}
    mit_extra_scope = diensttoken(aendern={**claims, "scope": ["openid"]})
    assert client.get(URL + ZIELTAG, headers=mit_extra_scope).status_code == 403
    ohne_scope = diensttoken(aendern=claims, weglassen=("scope",))
    assert client.get(URL + ZIELTAG, headers=ohne_scope).status_code == 200
    ait_daten.assert_called_once()


def test_statischer_schluessel_bleibt_auf_lokalen_simulator_beschraenkt(client, ait_daten, monkeypatch):
    monkeypatch.setenv("EG_PARTNER_TEST", "1")
    with TestClient(main.app, base_url="http://eg-aa-backend.machasing.com", client=("127.0.0.1", 50000)) as extern:
        assert extern.get(URL + ZIELTAG, headers=LOKALER_HEADER).status_code == 401
    ait_daten.assert_not_called()
    assert client.get(URL + ZIELTAG, headers=LOKALER_HEADER).status_code == 200


def test_unplausible_verteilung_wird_ausgelassen(client, ait_daten, diensttoken):
    ait_daten.return_value = [
        (datum, code, Decimal(90) if code == ANGEBOT else kwh, fehlend, voll)
        for datum, code, kwh, fehlend, voll in ait_daten.return_value
    ]
    daten = client.get(URL + ZIELTAG, headers=diensttoken()).json()
    assert daten["days"] == []
    assert daten["dataUntil"] is None
    assert daten["omittedDayCount"] == 3
    assert daten["incompleteDates"] == ["2026-10-25", "2026-10-26"]

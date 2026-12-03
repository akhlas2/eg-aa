import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from ait_tagessummen import ANGEBOT, GESAMTERZEUGUNG, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
import ait_tagessummen
import main


URL = "/ait/v1/tagessummen?von=2026-10-24&bis=2026-10-26"
AIT_HEADER = {"Authorization": "Bearer ait-test"}


@pytest.fixture
def ait_daten(monkeypatch):
    monkeypatch.setenv("OCTO_TENANT", "eg-aa")
    monkeypatch.setenv("EG_AIT_TAGESSUMMEN_KEY", "ait-test")
    monkeypatch.setenv("API_KEY", "betreiber-test")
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


def test_ait_liefert_nur_eg_aggregate_und_markiert_luecken(client, ait_daten):
    antwort = client.get(URL, headers=AIT_HEADER)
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
    ait_daten.assert_called_once_with("eg-aa", dt.date(2026, 10, 24), dt.date(2026, 10, 26))


@pytest.fixture
def client():
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        yield http


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer falsch"}, {"X-API-Key": "betreiber-test"}])
def test_fremde_oder_fehlende_berechtigung_wird_vor_db_abgewiesen(client, ait_daten, headers):
    assert client.get(URL, headers=headers).status_code == 401
    ait_daten.assert_not_called()


def test_ait_schluessel_gilt_nur_fuer_aggregate(client, ait_daten):
    assert client.get("/eg/tagessummen?datum=2026-10-24", headers={"X-API-Key": "ait-test"}).status_code == 401
    assert client.get("/dashboard/api/grundabrechnung?datum=2026-10-24", headers=AIT_HEADER).status_code == 404
    ait_daten.assert_not_called()


def test_prognose_stichtag_stoppt_zu_neue_daten(client, ait_daten):
    assert client.get(URL + "&liefertag=2026-10-27", headers=AIT_HEADER).status_code == 422
    ait_daten.assert_not_called()
    assert client.get(URL + "&liefertag=2026-10-28", headers=AIT_HEADER).status_code == 200
    ait_daten.assert_called_once()

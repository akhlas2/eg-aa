"""Dashboard-Rechte und Qualitätsanzeige ohne externe Dienste prüfen."""

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import main
from permissions import Benutzer, Rolle
from test_tagesbilanz_api import beispiel_qualitaet, beispiel_tagessummen


URL = "/dashboard/api/uebersicht?datum=2026-10-23"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    monkeypatch.setattr(main, "pruefe_eg_datenqualitaet", Mock(return_value=beispiel_qualitaet()))
    monkeypatch.setattr(main, "summen_eines_tags", Mock(return_value=beispiel_tagessummen()["tage"][0]))
    monkeypatch.setattr(main, "lade_tagessummen", Mock(side_effect=AssertionError("Port-Forward darf nicht benutzt werden")))
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as local:
        yield local


@pytest.mark.parametrize("rolle,mandant,dev,status", [
    (Rolle.ADMIN, "eg-aa", "0", 200),
    (Rolle.MITGLIED, "eg-aa", "1", 403),
    (Rolle.ADMIN, "fremd", "1", 403),
])
def test_dashboard_rechte(client, monkeypatch, rolle, mandant, dev, status):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", dev)
    benutzer = Benutzer("test", rolle, set(), mandant)
    monkeypatch.setitem(main.app.dependency_overrides, main.authentifiziere_benutzer, lambda: benutzer)
    response = client.get(URL)
    assert response.status_code == status
    if status == 200:
        assert response.json()["tagesbilanz"]["netto_kwh"] == -470.718
        main.pruefe_eg_datenqualitaet.assert_called_once()
    else:
        main.pruefe_eg_datenqualitaet.assert_not_called()


def test_anonym_nur_im_lokalen_entwicklungsmodus(client, monkeypatch):
    assert client.get(URL).status_code == 404
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    assert client.get(URL, headers={"X-API-Key": "test"}).status_code == 404
    assert client.get(URL, headers={"Host": "example.org"}).status_code == 404
    main.pruefe_eg_datenqualitaet.assert_not_called()
    assert client.get(URL).status_code == 200


def test_luecken_bleiben_sichtbar(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    qualitaet = beispiel_qualitaet(unvollstaendig=1)
    qualitaet["ergebnisse"] = [{"anker_id": "a1", "status": "unvollstaendig"}]
    main.pruefe_eg_datenqualitaet.return_value = qualitaet
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json()["tagesbilanz"] is None
    assert response.json()["datenqualitaet"]["ergebnisse"] == qualitaet["ergebnisse"]
    main.summen_eines_tags.assert_not_called()
    main.lade_tagessummen.assert_not_called()


def test_ausfall_tagessummen(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    main.summen_eines_tags.side_effect = RuntimeError("Testausfall")
    daten = client.get(URL).json()
    assert daten["tagesbilanz"] is None
    assert "Tagessummen" in daten["bilanzfehler"]
    assert daten["datenqualitaet"]["anzahl_anker"] == 36

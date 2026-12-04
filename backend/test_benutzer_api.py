"""HTTP-Zugriffsregeln mit lokalen Testidentitäten und simulierten Messdaten."""

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import main
from permissions import Benutzer, Rolle


GESAMT = "/eg/benutzer/datenqualitaet/gesamt?datum=2026-10-24"
EINZEL = "/eg/benutzer/datenqualitaet"
ABFRAGE = {"datum": "2026-10-24", "anker_id": "a1"}


def lese_qualitaet(client, route, **optionen):
    if route == EINZEL:
        return client.post(route, json=ABFRAGE, **optionen)
    return client.get(route, **optionen)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "lade_messdaten_anker", Mock(return_value=[
        {"rtId": "a1", "parent": {"items": [{"rtId": "z1"}]}}
    ]))
    monkeypatch.setattr(main, "lade_zeitstempel", Mock(return_value=[]))
    monkeypatch.setattr(main, "pruefe_eg_datenqualitaet", Mock(return_value={}))
    with TestClient(main.app) as client:
        yield client


@pytest.mark.parametrize("route", [GESAMT, EINZEL])
def test_dienstschluessel_ersetzt_keine_anmeldung(client, monkeypatch, route):
    monkeypatch.setenv("API_KEY", "test")
    monkeypatch.setattr(main, "API_KEY", "test")
    assert lese_qualitaet(client, route, headers={"X-API-Key": "test"}).status_code == 401
    main.lade_messdaten_anker.assert_not_called()
    main.pruefe_eg_datenqualitaet.assert_not_called()


@pytest.mark.parametrize("route,rolle,mandant,punkte,status", [
    (GESAMT, Rolle.ADMIN, "eg-aa", set(), 200),
    (GESAMT, Rolle.MITGLIED, "eg-aa", {"z1"}, 403),
    (GESAMT, Rolle.ADMIN, "fremd", set(), 403),
    (EINZEL, Rolle.ADMIN, "fremd", set(), 403),
    (EINZEL, Rolle.ADMIN, None, set(), 403),
    (EINZEL, Rolle.ADMIN, "eg-aa", set(), 200),
    (EINZEL, Rolle.MITGLIED, "eg-aa", {"z1"}, 200),
    (EINZEL, Rolle.MITGLIED, "eg-aa", {"a1"}, 403),
    (EINZEL, Rolle.MITGLIED, "eg-aa", {"z2"}, 403),
])
def test_zugriffsmatrix(client, monkeypatch, route, rolle, mandant, punkte, status):
    benutzer = Benutzer("test", rolle, punkte, mandant)
    monkeypatch.setitem(main.app.dependency_overrides, main.authentifiziere_benutzer, lambda: benutzer)
    assert lese_qualitaet(client, route).status_code == status
    if status == 403:
        main.lade_zeitstempel.assert_not_called()
        main.pruefe_eg_datenqualitaet.assert_not_called()


@pytest.mark.parametrize("anker,status", [
    ([], 403),
    ([{"rtId": "a1", "parent": {"items": []}}], 502),
])
def test_ohne_zuordnung_keine_messdaten(client, monkeypatch, anker, status):
    admin = Benutzer("test", Rolle.ADMIN, set(), "eg-aa")
    monkeypatch.setitem(main.app.dependency_overrides, main.authentifiziere_benutzer, lambda: admin)
    main.lade_messdaten_anker.return_value = anker
    assert lese_qualitaet(client, EINZEL).status_code == status
    main.lade_zeitstempel.assert_not_called()


def test_technischer_einzelabruf_verwendet_json_statt_url(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "test")
    route = "/eg/datenqualitaet"
    zugang = {"X-API-Key": "test"}
    assert client.post(route, json=ABFRAGE).status_code == 401
    assert client.get(route, params=ABFRAGE, headers=zugang).status_code == 405
    assert client.post(route, params=ABFRAGE, headers=zugang).status_code == 422
    main.lade_zeitstempel.assert_not_called()

    antwort = client.post(route, json=ABFRAGE, headers=zugang)
    assert antwort.status_code == 200 and antwort.json()["anker_id"] == "a1"
    assert antwort.headers["Cache-Control"] == "no-store"
    main.lade_zeitstempel.assert_called_once()

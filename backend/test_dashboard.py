"""Dashboard-Rechte und Qualitätsanzeige ohne externe Dienste prüfen."""

import datetime as dt
import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import main
from eg_data_quality import pruefe_eg_zeitraumtag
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


@pytest.mark.parametrize(("eingebracht", "status", "differenz"), [
    (967.673, "stimmig", 0.0),
    (967.674, "stimmig", -0.001),
    (968.673, "abweichung", -1.0),
    (None, "nicht_pruefbar", None),
])
def test_verteilungsabgleich_verwendet_vorhandene_tagessummen(client, monkeypatch, eingebracht, status, differenz):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    tag = beispiel_tagessummen()["tage"][0]
    for wert in tag["register"].values():
        wert["anzahl_werte"] = 96
    if eingebracht is not None:
        tag["register"]["1-1:2.9.0 G.01T"] = {"kwh": eingebracht, "anzahl_werte": 96}
    main.summen_eines_tags.return_value = tag
    antwort = client.get(URL)
    assert antwort.status_code == 200
    abgleich = antwort.json()["tagesbilanz"]["datenqualitaet"]["verteilungsabgleich"]
    assert abgleich["status"] == status
    assert abgleich.get("differenz_kwh") == differenz
    main.summen_eines_tags.assert_called_once_with(dt.date(2026, 10, 23))


def test_demo_rollenwechsel_begrenzt_datenzugriff(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    monkeypatch.setenv("EG_DASHBOARD_DEMO_ZAEHLPUNKT", "demo-z1")
    monkeypatch.setattr(main, "lade_messdaten_anker", Mock(return_value=[
        {"rtId": "demo-a1", "obisCode": "G.01", "parent": {"items": [{"rtId": "demo-z1"}]}},
        {"rtId": "fremd-a2", "obisCode": "G.03", "parent": {"items": [{"rtId": "fremd-z2"}]}},
    ]))
    monkeypatch.setattr(main, "lade_zeitstempel", Mock(return_value=[]))
    rolle = "/dashboard/api/demo/rolle"
    aktion = {"X-EG-AA-Action": "1"}
    gesamt = "/eg/benutzer/datenqualitaet/gesamt?datum=2026-10-23"
    einzel = "/eg/benutzer/datenqualitaet"
    datum = {"datum": "2026-10-23"}

    assert client.get(rolle).json()["rolle"] == "admin"
    assert client.post(rolle, params={"rolle": "mitglied"}).status_code == 403
    wechsel = client.post(rolle, params={"rolle": "mitglied"}, headers=aktion)
    assert wechsel.status_code == 204
    assert "HttpOnly" in wechsel.headers["Set-Cookie"]
    assert "SameSite=strict" in wechsel.headers["Set-Cookie"]
    assert client.get(rolle).json()["rolle"] == "mitglied"
    assert client.get("/dashboard/api/demo/messreihen").json() == {
        "messreihen": [{"anker_id": "demo-a1", "obis_code": "G.01"}],
    }
    assert client.post(einzel, json={**datum, "anker_id": "demo-a1"}).status_code == 200
    assert client.post(einzel, json={**datum, "anker_id": "fremd-a2"}).status_code == 403
    assert client.get(gesamt).status_code == 403
    assert client.get(URL).status_code == 403
    assert client.get("/dashboard/api/grundabrechnung?datum=2026-10-23").status_code == 403
    main.lade_zeitstempel.assert_called_once_with(dt.date(2026, 10, 23), "demo-a1")
    main.pruefe_eg_datenqualitaet.assert_not_called()

    assert client.post(rolle, params={"rolle": "admin"}, headers=aktion).status_code == 204
    assert client.get(rolle).json()["rolle"] == "admin"
    assert client.get(URL).status_code == 200
    assert client.get(gesamt).status_code == 200


def test_demo_sitzung_gilt_nur_lokal_im_entwicklungsmodus(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    monkeypatch.setenv("EG_DASHBOARD_DEMO_ZAEHLPUNKT", "demo-z1")
    rolle = "/dashboard/api/demo/rolle"
    aktion = {"X-EG-AA-Action": "1"}
    assert client.post(rolle, params={"rolle": "mitglied"}, headers=aktion).status_code == 204
    assert client.get(rolle, headers={"Host": "extern.example"}).status_code == 404
    with TestClient(main.app, base_url="http://localhost", client=("192.0.2.1", 50000)) as extern:
        assert extern.post(rolle, params={"rolle": "admin"}, headers=aktion).status_code == 404

    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    assert client.get(rolle).status_code == 404
    assert client.get("/dashboard/api/demo/messreihen").status_code == 404
    assert client.get("/eg/benutzer/datenqualitaet/gesamt?datum=2026-10-23").status_code == 401
    assert client.get(URL).status_code == 404


def test_abgelaufene_demo_sitzung_waehlt_nicht_automatisch_admin(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    client.cookies.set("eg_aa_demo", "ungueltig")
    assert client.get("/dashboard/api/demo/rolle").json()["rolle"] is None
    assert client.get(URL).status_code == 401
    main.pruefe_eg_datenqualitaet.assert_not_called()


def test_ausfall_tagessummen(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    main.summen_eines_tags.side_effect = RuntimeError("Testausfall")
    daten = client.get(URL).json()
    assert daten["tagesbilanz"] is None
    assert "Tagessummen" in daten["bilanzfehler"]
    assert daten["datenqualitaet"]["anzahl_anker"] == 36


def test_datenqualitaet_zeitraum_schuetzt_bereich_und_stream(client, monkeypatch):
    von, bis = dt.date(2026, 10, 24), dt.date(2026, 10, 25)
    ergebnisse = [{"datum": von.isoformat()}, {"datum": bis.isoformat()}]
    stream = Mock(return_value=iter(json.dumps(tag) + "\n" for tag in ergebnisse))
    monkeypatch.setattr(main, "datenqualitaet_zeitraum_stream", stream)
    pfad = "/dashboard/api/datenqualitaet/zeitraum"
    assert client.get(pfad, params={"von": von, "bis": bis}).status_code == 404
    stream.assert_not_called()
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    assert client.get(pfad, params={"von": bis, "bis": von}).status_code == 422
    antwort = client.get(pfad, params={"von": von, "bis": bis})
    assert antwort.status_code == 200
    assert antwort.headers["content-type"] == "application/x-ndjson"
    assert [json.loads(zeile) for zeile in antwort.text.splitlines()] == ergebnisse
    stream.assert_called_once_with(von, bis)


def test_zeitraumtag_erfasst_zeitumstellung_und_duplikate():
    zeile = {"rtId": "a", "timestamp": "2026-10-24T22:15:00Z"}

    def abfrage(_, variablen):
        erste_seite = variablen["nach"] is None
        seite = {"hasNextPage": erste_seite, "endCursor": "naechste" if erste_seite else None}
        return {"streamData": {"transientStreamDataQuery": {"simple": {"items": [
            {"rows": {"totalCount": 2, "pageInfo": seite, "items": [zeile]}},
        ]}}}}

    ergebnis = pruefe_eg_zeitraumtag(abfrage, "archiv", ["a", "b"], dt.date(2026, 10, 25))
    assert ergebnis["fehlende_intervalle"] == 199
    assert ergebnis["doppelte_zeitstempel"] == 1
    assert ergebnis["unvollstaendig"] == 2

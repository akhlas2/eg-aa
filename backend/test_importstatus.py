import datetime as dt
from decimal import Decimal
from unittest.mock import MagicMock, Mock

from fastapi.testclient import TestClient

import main
import tagessummen_db
from import_tagessummen import aggregierte_tagessummen, automatischer_zeitraum, letzter_abgeschlossener_liefertag


def test_automatik_beruecksichtigt_verteilung_und_wiederanlauf():
    vorher = dt.datetime(2026, 12, 3, 20, 29, tzinfo=dt.timezone.utc)
    nachher = vorher + dt.timedelta(minutes=1)
    assert letzter_abgeschlossener_liefertag(vorher) == dt.date(2026, 12, 1)
    assert letzter_abgeschlossener_liefertag(nachher) == dt.date(2026, 12, 2)

    luecke = dt.date(2026, 10, 31)
    assert automatischer_zeitraum(nachher, luecke, None) == (dt.date(2026, 11, 1), dt.date(2026, 12, 2))
    assert automatischer_zeitraum(nachher, dt.date(2026, 12, 1), None) == (
        dt.date(2026, 11, 26), dt.date(2026, 12, 2)
    )
    assert automatischer_zeitraum(nachher, dt.date(2026, 12, 2), dt.date(2026, 12, 2)) is None


def test_importstatus_verwendet_dashboard_zugriff(monkeypatch):
    abfrage = Mock(return_value={"letzter_erfolg": None})
    monkeypatch.setattr(main, "lade_importstatus", abfrage)
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        assert http.get("/dashboard/api/importstatus").status_code == 404
        abfrage.assert_not_called()
        monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
        assert http.get("/dashboard/api/importstatus").json() == {"letzter_erfolg": None}
    abfrage.assert_called_once_with("eg-aa")


def test_datenstand_bleibt_nach_import_eines_aelteren_tages_aktuell(monkeypatch):
    verbindung = MagicMock()
    db = verbindung.__enter__.return_value
    neuester_tag = dt.date(2026, 12, 1)
    nachimportierter_tag = dt.date(2026, 10, 24)
    db.execute.side_effect = [
        Mock(**{"fetchone.return_value": ("importstatus", "tagessummen")}),
        Mock(**{"fetchone.return_value": (neuester_tag,)}),
        Mock(**{"fetchone.return_value": (
            nachimportierter_tag, dt.datetime(2026, 12, 2, tzinfo=dt.timezone.utc), 3456, 0, neuester_tag,
        )}),
    ]
    monkeypatch.setattr(tagessummen_db, "verbinde_tagessummen", lambda: verbindung)

    status = tagessummen_db.lade_importstatus("eg-aa")

    assert status["daten_bis"] == "2026-12-01"
    assert status["letzter_liefertag"] == "2026-10-24"


def test_importprotokoll_ist_nur_fuer_admin_verfuegbar(monkeypatch):
    abfrage = Mock(return_value=[])
    monkeypatch.setattr(main, "lade_importlaeufe", abfrage)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setenv("EG_DASHBOARD_DEMO_ZAEHLPUNKT", "demo-z1")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    pfad = "/dashboard/api/importlaeufe"
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        assert http.get(pfad).status_code == 404
        monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
        assert http.get(pfad).json() == {"laeufe": []}
        assert http.post(
            "/dashboard/api/demo/rolle?rolle=mitglied", headers={"X-EG-AA-Action": "1"},
        ).status_code == 204
        assert http.get(pfad).status_code == 403
    abfrage.assert_called_once_with("eg-aa")


def test_historie_erhaelt_qualitaetsmengen_und_markiert_fehlende_register():
    def gruppe(qualitaet, anzahl, summe):
        werte = {
            "rtId": "a", "ObisCode": "G.01", "DataQuality": qualitaet, "Amount.Unit": "KWh",
            "amountvalue_count": anzahl, "amountvalue_sum": summe, "amountvalue_min": 0,
        }
        return {"cells": {"items": [{"attributePath": feld, "value": wert} for feld, wert in werte.items()]}}

    datum = dt.date(2026, 10, 25)
    anker = {"a": ("punkt-a", "G.01"), "b": ("punkt-b", "G.03")}
    vorhandene, fehlende = aggregierte_tagessummen(datum, anker, [gruppe("L1", 99, "8.5"), gruppe("L3", 1, "1.5")])
    assert vorhandene[5:] == (Decimal(10), Decimal("8.5"), 100, 0, 1)
    assert fehlende[5:] == (None, None, 0, 100, 0)


def test_import_unterscheidet_gemessene_null_von_fehlendem_wert():
    datum = dt.date(2026, 12, 7)
    anker = {"a": ("punkt-a", "G.01"), "b": ("punkt-b", "G.01")}
    werte = {
        "rtId": "a", "ObisCode": "G.01", "DataQuality": "L1", "Amount.Unit": "KWh",
        "amountvalue_count": 96, "amountvalue_sum": 0, "amountvalue_min": 0,
    }
    gruppe = {"cells": {"items": [{"attributePath": feld, "value": wert} for feld, wert in werte.items()]}}
    null, fehlend = aggregierte_tagessummen(datum, anker, [gruppe])
    assert null[5:] == (Decimal(0), Decimal(0), 96, 0, 0)
    assert fehlend[5:] == (None, None, 0, 96, 0)

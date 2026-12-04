import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

from fastapi.testclient import TestClient

import main
import tagessummen_db
from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
from tagessummen_db import GESAMTERZEUGUNG, monatsprofil_aus_registern
from data_quality import tagesfenster
from viertelstunden_db import registersummen_stimmen, tagesprofil_aus_registern


def test_monatsquoten_aus_summen_und_vollstaendigen_tagen():
    register = (GESAMTVERBRAUCH, GESAMTERZEUGUNG, VERBRAUCH, ANGEBOT, UEBERSCHUSS)
    zeilen = []
    for tag, mengen, fehlend in (
        (1, (100, 50, 25, 50, 25), 0),
        (2, (300, 240, 150, 200, 50), 0),
        (3, (900, 0, 0, 0, 0), 1),
    ):
        for code, kwh in zip(register, mengen):
            zeilen.append((dt.date(2026, 10, tag), code, Decimal(kwh), fehlend, True))
    (monat,) = monatsprofil_aus_registern(zeilen)
    assert monat["tage_importiert"] == 3
    assert monat["tage_vollstaendig"] == 2
    assert monat["tage_kalender"] == 31
    assert monat["verbrauch_kwh"] == 400
    assert monat["deckungsgrad_prozent"] == Decimal("43.75")
    assert monat["ueberschussquote_prozent"] == 30


def test_tagesprofil_unterscheidet_nullmenge_und_datenluecke_bei_zeitumstellung():
    tag = dt.date(2026, 10, 25)
    beginn, ende = tagesfenster(tag)
    viertelstunde = dt.timedelta(minutes=15)
    profil = tagesprofil_aus_registern(tag, [
        (beginn + viertelstunde, GESAMTVERBRAUCH, Decimal("3.5")),
        (beginn + viertelstunde, GESAMTERZEUGUNG, Decimal(0)),
        (ende, UEBERSCHUSS, Decimal("0.25")),
    ])
    assert len(profil) == 100
    assert profil[0] == {
        "beginn": beginn.isoformat(),
        "verbrauch_kwh": 3.5,
        "erzeugung_kwh": 0.0,
        "eigendeckung_kwh": None,
        "ueberschuss_kwh": None,
    }
    assert profil[-1]["beginn"] == (ende - viertelstunde).isoformat()
    assert profil[-1]["ueberschuss_kwh"] == 0.25
    assert tagesprofil_aus_registern(tag, []) == []


def test_archivabgleich_toleriert_nur_kleinste_rundungsabweichungen():
    referenz = (Decimal("80.00000000000003"), Decimal(80), 96, 0, 0)
    assert registersummen_stimmen(referenz, (Decimal(80), Decimal(80), 96, 0, 0))
    assert not registersummen_stimmen(referenz, (Decimal("80.001"), Decimal(80), 96, 0, 0))
    assert not registersummen_stimmen(referenz, (Decimal(80), None, 96, 0, 0))
    assert not registersummen_stimmen(referenz, (Decimal(80), Decimal(80), 95, 0, 1))


def test_tagesprofil_get_liest_post_importiert_nur_nach_admin_aktion(monkeypatch):
    importieren = Mock()
    lesen = Mock(return_value={"intervalle": []})
    monkeypatch.setattr(main, "importiere_viertelstunden", importieren)
    monkeypatch.setattr(main, "lade_tagesprofil", lesen)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setenv("EG_DASHBOARD_DEMO_ZAEHLPUNKT", "demo-z1")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    pfad = "/dashboard/api/tagesprofil?datum=2026-11-02"
    aktion = {"X-EG-AA-Action": "1"}
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        assert http.get(pfad).status_code == 200
        assert http.post(pfad).status_code == 403
        importieren.assert_not_called()
        assert http.post("/dashboard/api/tagesprofil", headers=aktion).status_code == 422
        assert http.post(pfad, headers=aktion).status_code == 200
        importieren.assert_called_once_with(dt.date(2026, 11, 2), falls_fehlend=True)
        assert http.post("/dashboard/api/demo/rolle?rolle=mitglied", headers=aktion).status_code == 204
        assert http.post(pfad, headers=aktion).status_code == 403
        importieren.assert_called_once()


def test_monatsprofil_reicht_datumsgrenze_und_mandant_an_postgres(monkeypatch):
    abfrage = Mock(return_value={"monate": []})
    monkeypatch.setattr(main, "lade_monatsprofil", abfrage)
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    url = "/dashboard/api/monatsprofil?datum=2026-10-31"
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        assert http.get(url).status_code == 404
        abfrage.assert_not_called()
        monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
        assert http.get(url).json() == {"monate": []}
        abfrage.assert_called_once_with("eg-aa", dt.date(2026, 10, 31), None)
        assert http.get(url + "&zeitraum=alle").status_code == 200
        abfrage.assert_called_with("eg-aa", dt.date(2026, 10, 31), "alle")


def test_zeitraumquoten_aus_energiesummen_statt_monatsdurchschnitt(monkeypatch):
    von, bis = dt.date(2026, 9, 2), dt.date(2026, 10, 1)
    register = (GESAMTVERBRAUCH, GESAMTERZEUGUNG, VERBRAUCH, ANGEBOT, UEBERSCHUSS)
    zeilen = [
        (datum, code, Decimal(kwh), 0, True)
        for datum, mengen in ((von, (10, 20, 10, 20, 10)), (bis, (90, 80, 40, 80, 20)))
        for code, kwh in zip(register, mengen)
    ]
    abfrage = Mock(return_value=zeilen)
    monkeypatch.setattr(tagessummen_db, "lade_register", abfrage)
    profil = tagessummen_db.lade_monatsprofil("eg-aa", bis, "30")
    abfrage.assert_called_once_with("eg-aa", von, bis)
    assert profil["von"] == von.isoformat()
    assert profil["kennzahlen"] == {
        "tage_vollstaendig": 2, "deckungsgrad_prozent": 50, "ueberschussquote_prozent": 30,
    }

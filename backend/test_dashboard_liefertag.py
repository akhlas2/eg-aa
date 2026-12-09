"""Zustände und Abgrenzung der vorläufigen Rohmengen zur Tagesbilanz."""
import datetime as dt
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import main
from dashboard_liefertag import termine
from grundabrechnung import ANGEBOT, GESAMTERZEUGUNG, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH


TAG = dt.date(2026, 12, 8)
URL = f"/dashboard/api/uebersicht?datum={TAG}"


def zeile(punkt, code, werte, soll=96, ausgeschlossen=0):
    return (
        "eg-aa", TAG, punkt, code, f"{punkt}-{code}", Decimal(werte) if werte else None,
        Decimal(werte - ausgeschlossen) if werte > ausgeschlossen else None, werte,
        soll - werte, ausgeschlossen,
    )


@pytest.fixture
def dashboard(monkeypatch):
    class Uhr(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 9, 17, tzinfo=dt.timezone.utc).astimezone(tz)

    monkeypatch.setattr(main, "dt", SimpleNamespace(datetime=Uhr, timezone=dt.timezone))
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setattr(main, "lade_tagesimport", Mock(return_value="nicht_importiert"))
    monkeypatch.setattr(main, "gesamtqualitaet", Mock())
    monkeypatch.setattr(main, "lade_tag", Mock())
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        yield http


def stamm(reihen):
    vollstaendig = sum(r[8] == 0 for r in reihen)
    main.gesamtqualitaet.return_value = {
        "anzahl_anker": len(reihen), "zaehlpunkte": [],
        "zusammenfassung": {"vollstaendig": vollstaendig, "unvollstaendig": len(reihen) - vollstaendig, "fehler": 0},
    }
    main.lade_tag.return_value = reihen


@pytest.mark.parametrize(("werte", "soll"), [(95, 96), (92, 96), (0, 96), (16, 20)])
def test_vorschau_hat_kein_netto_und_zeigt_tatsaechliche_abdeckung(dashboard, werte, soll):
    stamm([
        zeile("alt", GESAMTVERBRAUCH, 96),
        zeile("teilnehmer", GESAMTVERBRAUCH, werte, soll=soll),
        zeile("pv", GESAMTERZEUGUNG, 96, ausgeschlossen=4),
        zeile("alt", VERBRAUCH, 96), zeile("pv", ANGEBOT, 96), zeile("pv", UEBERSCHUSS, 96),
    ])
    antwort = dashboard.get(URL).json()
    assert antwort["status"] == "unvollstaendig"
    assert antwort["postgresql_status"] == "nicht_faellig"
    assert antwort["tagesbilanz"] is None
    assert antwort["werte_ausserhalb_l1_l2"] == 4
    assert antwort["rohmengen"] == {
        "verbrauch": {"kwh": 96 + werte, "werte": 96 + werte, "erwartet": 96 + soll},
        "erzeugung": {"kwh": 92, "werte": 92, "erwartet": 96},
    }


def test_verteilung_und_nachlieferung_aendern_den_status_beim_neuen_abruf(dashboard):
    reihen = [
        zeile("verbrauch", GESAMTVERBRAUCH, 96), zeile("pv", GESAMTERZEUGUNG, 96),
        zeile("verbrauch", VERBRAUCH, 0), zeile("pv", ANGEBOT, 0), zeile("pv", UEBERSCHUSS, 0),
    ]
    stamm(reihen)
    vorher = dashboard.get(URL).json()
    assert vorher["status"] == "verteilung_ausstehend"
    assert vorher["termine"]["verteilung"] == "2026-12-09T21:00:00+01:00"
    assert vorher["termine"]["import"] == "2026-12-09T21:30:00+01:00"
    assert vorher["tagesbilanz"] is None
    assert vorher["rohmengen"]["verbrauch"]["werte"] == 96

    stamm(reihen[:2] + [zeile(p, c, 96) for p, c in (
        ("verbrauch", VERBRAUCH), ("pv", ANGEBOT), ("pv", UEBERSCHUSS),
    )])
    assert dashboard.get(URL).json()["status"] == "vollstaendig"
    main.lade_tagesimport.return_value = "gespeichert"
    nachher = dashboard.get(URL).json()
    assert nachher["postgresql_status"] == "gespeichert"
    assert nachher["tagesbilanz"] is not None
    assert nachher["rohmengen"] is None


def test_rohdaten_fehlen_und_importfehler_bleiben_getrennt(dashboard):
    stamm([zeile("verbrauch", GESAMTVERBRAUCH, 0), zeile("verbrauch", VERBRAUCH, 0)])
    main.lade_tagesimport.return_value = "importfehler"
    antwort = dashboard.get(URL).json()
    assert antwort["status"] == "rohdaten_fehlen"
    assert antwort["postgresql_status"] == "importfehler"
    assert antwort["rohmengen"]["verbrauch"] == {"kwh": None, "werte": 0, "erwartet": 96}

    main.gesamtqualitaet.side_effect = main.HTTPException(502, "OctoMesh nicht erreichbar")
    assert dashboard.get(URL).json()["status"] == "abruffehler"


def test_heute_und_zukunft_loesen_keinen_historischen_abruf_aus(dashboard):
    assert dashboard.get("/dashboard/api/uebersicht?datum=2026-12-09").json()["status"] == "laeuft"
    assert dashboard.get("/dashboard/api/uebersicht?datum=2026-12-10").json()["status"] == "zukunft"
    main.lade_tagesimport.assert_not_called()
    main.gesamtqualitaet.assert_not_called()


def test_utc_termine_werden_in_wiener_sommerzeit_umgerechnet():
    geplant = termine(dt.date(2026, 7, 8))
    assert geplant["rohdaten"].isoformat() == "2026-07-09T06:30:00+02:00"
    assert geplant["verteilung"].isoformat() == "2026-07-09T22:00:00+02:00"
    assert geplant["import"].isoformat() == "2026-07-09T22:30:00+02:00"

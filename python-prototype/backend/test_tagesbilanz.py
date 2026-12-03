
"""Unit-Tests für die Tagesbilanz von EG-AA."""

import pytest

from tagesbilanz import berechne_tagesbilanz


def test_tagesbilanz_eg_aa():
    """Prüft die Berechnung mit den realen Tageswerten vom 23.10.2026."""

    tagessummen = {
        "mandant": "eg-aa",
        "tage": [
            {
                "datum": "2026-10-23",
                "register": {
                    "1-1:1.9.0 G.01": {"kwh": 1438.391},
                    "1-1:2.9.0 G.03": {"kwh": 819.510},
                    "1-1:2.9.0 P.01T": {"kwh": 148.163},
                },
            }
        ],
    }

    ergebnis = berechne_tagesbilanz(tagessummen)

    assert ergebnis["mandant"] == "eg-aa"
    assert ergebnis["datum"] == "2026-10-23"

    assert ergebnis["verbrauch_kwh"] == pytest.approx(1438.391)
    assert ergebnis["eigendeckung_kwh"] == pytest.approx(819.510)
    assert ergebnis["ueberschuss_kwh"] == pytest.approx(148.163)

    assert ergebnis["fehlmenge_kwh"] == pytest.approx(618.881)
    assert ergebnis["netto_kwh"] == pytest.approx(-470.718)

    assert ergebnis["position"] == "DEMAND"
    assert ergebnis["menge_kwh"] == pytest.approx(470.718)


def test_fehlendes_register():
    """Fehlende Pflichtregister dürfen nicht unbemerkt bleiben."""

    tagessummen = {
        "mandant": "eg-aa",
        "tage": [
            {
                "datum": "2026-10-23",
                "register": {
                    "1-1:1.9.0 G.01": {"kwh": 1438.391},
                },
            }
        ],
    }

    with pytest.raises(ValueError, match="Erforderliche Register fehlen"):
        berechne_tagesbilanz(tagessummen)


def test_mehrere_tage():
    """Die Funktion darf nicht mehrere Tage gleichzeitig verrechnen."""

    tagessummen = {
        "mandant": "eg-aa",
        "tage": [
            {"datum": "2026-10-23", "register": {}},
            {"datum": "2026-10-24", "register": {}},
        ],
    }

    with pytest.raises(ValueError, match="Genau ein Liefertag"):
        berechne_tagesbilanz(tagessummen)

import datetime as dt
import unittest

from data_quality import pruefe_vollstaendigkeit


class TestDatenqualitaet(unittest.TestCase):

    def test_normaler_tag(self):
        ergebnis = pruefe_vollstaendigkeit(dt.date(2026, 10, 23), 96)
        self.assertEqual(ergebnis["erwartete_intervalle"], 96)
        self.assertTrue(ergebnis["vollstaendig"])

    def test_sommerzeitumstellung(self):
        ergebnis = pruefe_vollstaendigkeit(dt.date(2026, 3, 29), 92)
        self.assertEqual(ergebnis["erwartete_intervalle"], 92)
        self.assertTrue(ergebnis["vollstaendig"])

    def test_winterzeitumstellung(self):
        ergebnis = pruefe_vollstaendigkeit(dt.date(2026, 10, 25), 100)
        self.assertEqual(ergebnis["erwartete_intervalle"], 100)
        self.assertTrue(ergebnis["vollstaendig"])

    def test_fehlende_werte(self):
        ergebnis = pruefe_vollstaendigkeit(dt.date(2026, 10, 23), 80)
        self.assertEqual(ergebnis["fehlende_werte"], 16)
        self.assertFalse(ergebnis["vollstaendig"])

    def test_zu_viele_werte(self):
        ergebnis = pruefe_vollstaendigkeit(dt.date(2026, 10, 23), 98)
        self.assertEqual(ergebnis["status"], "zu_viele_werte")


if __name__ == "__main__":
    unittest.main()


def test_teilnahme_status_unterscheidet_alte_tage_und_fehlende_anker(monkeypatch):
    from datetime import date
    from eg_data_quality import pruefe_stammdaten_tag

    def verbindung(items):
        return {"items": items, "totalCount": len(items), "pageInfo": {"hasNextPage": False}}

    punkt = {
        "rtId": "neu", "name": "Neuer Zähler", "meteringPointNumber": "123", "state": "ACTIVE",
        "periods": verbindung([{"timeRange": {
            "from": "2026-12-06T23:00:00Z", "to": "2027-01-01T00:00:00Z",
        }}]),
    }
    stammdaten = {
        "energyCommunityConsumer": verbindung([punkt]),
        "energyCommunityProducer": verbindung([]),
        "basicEnergyEnergyMeasurement": verbindung([]),
    }
    alt = pruefe_stammdaten_tag(None, "archiv", stammdaten, date(2026, 12, 6))
    assert alt["anzahl_anker"] == 0
    assert alt["zaehlpunkte"][0]["status"] == "keine_teilnahme"
    neu = pruefe_stammdaten_tag(None, "archiv", stammdaten, date(2026, 12, 7))
    assert neu["zusammenfassung"]["unvollstaendig"] == 2
    assert neu["zaehlpunkte"][0]["status"] == "keine_messreihe"
    assert all(zeile["datenqualitaet"]["fehlende_intervalle"] == 96 for zeile in neu["ergebnisse"])


def test_teilnahme_ausschliesslich_erwartete_viertelstunden():
    from datetime import date
    from data_quality import pruefe_zeitstempel, tagesintervalle

    tag = date(2026, 10, 25)
    _, _, intervalle = tagesintervalle(tag)
    erwartet = set(sorted(intervalle)[50:])
    ergebnis = pruefe_zeitstempel(tag, [t.isoformat() for t in intervalle], erwartet)
    assert ergebnis["vollstaendig"]
    assert ergebnis["vorhandene_werte"] == 50

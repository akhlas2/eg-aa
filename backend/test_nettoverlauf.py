import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

from fastapi.testclient import TestClient

import main
from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
from tagessummen_db import nettoverlauf_aus_registern


def test_nettoverlauf_unterscheidet_importluecke_messluecke_und_nullbilanz():
    von = dt.date(2026, 9, 26)
    zweiter = von + dt.timedelta(days=1)
    dritter = von + dt.timedelta(days=2)
    zeilen = [
        (zweiter, GESAMTVERBRAUCH, Decimal(10), 0, True),
        (zweiter, VERBRAUCH, Decimal(7), 2, True),
        (zweiter, ANGEBOT, Decimal(8), 0, True),
        (zweiter, UEBERSCHUSS, Decimal(1), 0, True),
        (dritter, GESAMTVERBRAUCH, Decimal(10), 0, True),
        (dritter, VERBRAUCH, Decimal(7), 0, True),
        (dritter, ANGEBOT, Decimal(10), 0, True),
        (dritter, UEBERSCHUSS, Decimal(3), 0, True),
    ]
    tage = nettoverlauf_aus_registern("eg-aa", von, zeilen)["tage"]
    assert len(tage) == 30
    assert tage[0] == {"datum": "2026-09-26", "status": "nicht_importiert", "netto_kwh": None}
    assert tage[1] == {"datum": "2026-09-27", "status": "unvollstaendig", "netto_kwh": None}
    assert tage[2] == {
        "datum": "2026-09-28", "status": "vollstaendig", "netto_kwh": 0.0, "position": "BALANCED",
    }


def test_nettoverlauf_verwendet_dashboard_zugriff(monkeypatch):
    abfrage = Mock(return_value={"tage": []})
    monkeypatch.setattr(main, "lade_nettoverlauf", abfrage)
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    url = "/dashboard/api/nettoverlauf?datum=2026-10-25"
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        assert http.get(url).status_code == 404
        abfrage.assert_not_called()
        monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
        assert http.get(url).json() == {"tage": []}
        abfrage.assert_called_once_with("eg-aa", dt.date(2026, 10, 25), 30)
        assert http.get(url + "&zeitraum=90").status_code == 200
        abfrage.assert_called_with("eg-aa", dt.date(2026, 10, 25), 90)
        assert http.get(url + "&zeitraum=alle").status_code == 200
        abfrage.assert_called_with("eg-aa", dt.date(2026, 10, 25), None)
        assert http.get(url + "&zeitraum=31").status_code == 422
        assert http.get("/dashboard/api/nettoverlauf?datum=0001-01-01&zeitraum=365").status_code == 422

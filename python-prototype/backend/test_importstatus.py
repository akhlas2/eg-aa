import datetime as dt
from unittest.mock import Mock

from fastapi.testclient import TestClient

import main
from import_tagessummen import automatischer_zeitraum, letzter_abgeschlossener_liefertag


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

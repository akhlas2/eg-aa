
"""API-Tests für Tagessummen und Tagesbilanz mit simulierten OctoMesh-Daten."""

import datetime as dt
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from main import app


client = TestClient(app)
ZUGANG = {"X-API-Key": "eg-aa-test"}


@pytest.fixture(autouse=True)
def dienstschluessel(monkeypatch):
    monkeypatch.setenv("API_KEY", ZUGANG["X-API-Key"])


def beispiel_tagessummen():
    """Simulierte Tagessummen für den 23.10.2026."""
    return {
        "mandant": "eg-aa",
        "tage": [{
            "datum": "2026-10-23",
            "register": {
                "1-1:1.9.0 G.01": {"kwh": 1438.391},
                "1-1:2.9.0 G.03": {"kwh": 819.510},
                "1-1:2.9.0 P.01T": {"kwh": 148.163},
            },
        }],
    }


def beispiel_qualitaet(unvollstaendig=0, fehler=0):
    """Simulierte Datenqualitätsprüfung für 36 Anker."""
    return {
        "anzahl_anker": 36,
        "zusammenfassung": {
            "vollstaendig": 36 - unvollstaendig - fehler,
            "unvollstaendig": unvollstaendig,
            "fehler": fehler,
        },
    }


def test_api_vollstaendige_daten():
    """Bei vollständigen Daten muss die Bilanz berechnet werden."""

    with (
        patch(
            "main.pruefe_eg_datenqualitaet",
            return_value=beispiel_qualitaet(),
        ),
        patch(
            "main.summen_eines_tags",
            return_value=beispiel_tagessummen()["tage"][0],
        ) as summen,
    ):
        antwort = client.get(
            "/eg/tagesbilanz?datum=2026-10-23", headers=ZUGANG
        )

    assert antwort.status_code == 200

    daten = antwort.json()

    assert daten["position"] == "DEMAND"
    assert daten["netto_kwh"] == -470.718
    assert daten["datenqualitaet"]["zeitstempel_vollstaendig"] is True
    summen.assert_called_once_with(dt.date(2026, 10, 23))


def test_api_tagessummen_direkt_aus_octomesh(monkeypatch):
    monkeypatch.setattr("main.TENANT", "eg-aa")
    tag = beispiel_tagessummen()["tage"][0]
    with patch("main.summen_eines_tags", return_value=tag) as summen:
        antwort = client.get(
            "/eg/tagessummen?datum=2026-10-23", headers=ZUGANG
        )

    assert antwort.status_code == 200
    assert antwort.json()["mandant"] == "eg-aa"
    assert antwort.json()["tage"] == [tag]
    summen.assert_called_once_with(dt.date(2026, 10, 23))


def test_zeitraum_und_bisheriger_pfad_liefern_dieselben_summen():
    with patch("main.summen_eines_tags", side_effect=lambda tag: {"datum": tag.isoformat()}):
        params = {"von": "2026-10-23", "bis": "2026-10-24"}
        antwort = client.get("/eg/tagessummen", params=params, headers=ZUGANG)
        bisher = client.get("/tagessummen", params=params, headers=ZUGANG)

    assert antwort.status_code == bisher.status_code == 200
    assert antwort.headers["X-Pod"] == bisher.headers["X-Pod"]
    assert antwort.json() == bisher.json()
    assert [tag["datum"] for tag in antwort.json()["tage"]] == ["2026-10-23", "2026-10-24"]


@pytest.mark.parametrize("params,status", [
    ({}, 422),
    ({"von": "2026-10-23"}, 422),
    ({"datum": "2026-10-23", "von": "2026-10-23", "bis": "2026-10-24"}, 422),
    ({"von": "2026-10-24", "bis": "2026-10-23"}, 400),
    ({"von": "2026-10-23", "bis": "2026-11-23"}, 400),
    ({"datum": "9999-12-31"}, 400),
])
def test_tagessummen_lehnt_ungueltige_datumswahl_ab(params, status):
    with patch("main.summen_eines_tags") as summen:
        antwort = client.get("/eg/tagessummen", params=params, headers=ZUGANG)
    assert antwort.status_code == status
    summen.assert_not_called()


def test_swagger_zeigt_eine_tagessummen_route_und_passende_zugaenge():
    schema = client.get("/openapi.json").json()
    routen = schema["paths"]
    assert "/tagessummen" not in routen
    assert "/datenqualitaet/test" not in routen
    assert routen["/eg/tagessummen"]["get"]["security"] == [{"EGAAApiKey": []}]
    assert routen["/ait/v1/tagessummen"]["get"]["security"] == [{"AITTagessummen": []}]
    for route, security in (
        ("/eg/datenqualitaet", "EGAAApiKey"),
        ("/eg/benutzer/datenqualitaet", "EGAAUserToken"),
    ):
        assert set(routen[route]) == {"post"}
        operation = routen[route]["post"]
        assert operation["security"] == [{security: []}]
        assert "application/json" in operation["requestBody"]["content"]
        assert not operation.get("parameters")
    assert schema["components"]["securitySchemes"]["EGAAApiKey"]["name"] == "X-API-Key"
    prognose = routen["/dashboard/api/prognose"]
    assert prognose["get"]["summary"] != prognose["post"]["summary"]
    for operation in (prognose["post"], routen["/dashboard/api/testmarkt"]["post"]):
        assert any(p["name"] == "X-EG-AA-Action" for p in operation["parameters"])


@pytest.mark.parametrize("route", ["tagessummen", "tagesbilanz"])
def test_api_tagessummen_octomesh_fehler(route):
    with (
        patch("main.pruefe_eg_datenqualitaet", return_value=beispiel_qualitaet()),
        patch("main.summen_eines_tags", side_effect=RuntimeError("OctoMesh-Fehler")),
    ):
        antwort = client.get(
            f"/eg/{route}?datum=2026-10-23", headers=ZUGANG
        )

    assert antwort.status_code == 502
    assert antwort.json()["detail"] == "Tagessummen konnten nicht aus OctoMesh geladen werden."


def test_api_unvollstaendige_daten():
    """Unvollständige Daten müssen abgelehnt werden."""

    with (
        patch(
            "main.pruefe_eg_datenqualitaet",
            return_value=beispiel_qualitaet(unvollstaendig=1),
        ),
        patch("main.summen_eines_tags") as lade_mock,
    ):
        antwort = client.get(
            "/eg/tagesbilanz?datum=2026-10-23", headers=ZUGANG
        )

        lade_mock.assert_not_called()

    assert antwort.status_code == 422
    assert antwort.json()["detail"]["datenqualitaet"]["unvollstaendig"] == 1


def test_api_datenqualitaet_fehler():
    """Bei einem Fehler der Qualitätsprüfung muss HTTP 502 kommen."""

    with (
        patch(
            "main.pruefe_eg_datenqualitaet",
            side_effect=RuntimeError("Simulierter OctoMesh-Fehler"),
        ),
        patch("main.summen_eines_tags") as lade_mock,
    ):
        antwort = client.get(
            "/eg/tagesbilanz?datum=2026-10-23", headers=ZUGANG
        )

        lade_mock.assert_not_called()

    assert antwort.status_code == 502
    assert antwort.json()["detail"] == (
        "Datenqualitätsprüfung fehlgeschlagen"
    )

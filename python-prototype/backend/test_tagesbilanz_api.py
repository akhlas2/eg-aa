
"""API-Tests für die Tagesbilanz mit simulierten Daten."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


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
        patch("main.pruefe_schluessel"),
        patch(
            "main.pruefe_eg_datenqualitaet",
            return_value=beispiel_qualitaet(),
        ),
        patch(
            "main.lade_tagessummen",
            return_value=beispiel_tagessummen(),
        ),
    ):
        antwort = client.get(
            "/eg/tagesbilanz?datum=2026-10-23"
        )

    assert antwort.status_code == 200

    daten = antwort.json()

    assert daten["position"] == "DEMAND"
    assert daten["netto_kwh"] == -470.718
    assert daten["datenqualitaet"]["zeitstempel_vollstaendig"] is True


def test_api_unvollstaendige_daten():
    """Unvollständige Daten müssen abgelehnt werden."""

    with (
        patch("main.pruefe_schluessel"),
        patch(
            "main.pruefe_eg_datenqualitaet",
            return_value=beispiel_qualitaet(unvollstaendig=1),
        ),
        patch("main.lade_tagessummen") as lade_mock,
    ):
        antwort = client.get(
            "/eg/tagesbilanz?datum=2026-10-23"
        )

        lade_mock.assert_not_called()

    assert antwort.status_code == 422
    assert antwort.json()["detail"]["datenqualitaet"]["unvollstaendig"] == 1


def test_api_datenqualitaet_fehler():
    """Bei einem Fehler der Qualitätsprüfung muss HTTP 502 kommen."""

    with (
        patch("main.pruefe_schluessel"),
        patch(
            "main.pruefe_eg_datenqualitaet",
            side_effect=RuntimeError("Simulierter OctoMesh-Fehler"),
        ),
        patch("main.lade_tagessummen") as lade_mock,
    ):
        antwort = client.get(
            "/eg/tagesbilanz?datum=2026-10-23"
        )

        lade_mock.assert_not_called()

    assert antwort.status_code == 502
    assert antwort.json()["detail"] == (
        "Datenqualitätsprüfung fehlgeschlagen"
    )

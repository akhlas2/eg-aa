import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

import httpx
import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main
import partner
import tagessummen_db
from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH


TAG = dt.date(2026, 10, 26)


def ergebnis(netto, stichtag="2026-10-24"):
    return {
        "requestId": str(partner.auftragsnummer("eg-aa", TAG)),
        "communityId": "eg-aa", "deliveryDay": TAG.isoformat(), "status": "DONE",
        "result": {
            "consumptionKwh": 1438.391, "productionKwh": 962.201,
            "netKwh": netto, "dataUntil": stichtag, "modelVersion": "baseline-test",
            "quality": {"backtestMaeNetKwh": None, "backtestDays": 0},
            "weatherSource": "fallback", "weatherFallback": True,
        },
    }


def test_ait_post_202_und_get_mit_stabiler_auftragsnummer(monkeypatch):
    nummer = str(partner.auftragsnummer("eg-aa", TAG))
    anfragen = []

    def antwort(request):
        anfragen.append((request.method, request.url.path))
        if request.method == "POST":
            import json
            assert json.loads(request.content) == {
                "requestId": nummer, "communityId": "eg-aa", "deliveryDay": TAG.isoformat(),
            }
            return httpx.Response(202, json={"requestId": nummer, "status": "PENDING"})
        return httpx.Response(200, json=ergebnis(-476.265))

    monkeypatch.setattr(partner, "partner_client", lambda _: httpx.Client(
        base_url="http://test/", transport=httpx.MockTransport(antwort),
    ))
    assert partner.prognose("eg-aa", TAG, anfragen=True).status == "PENDING"
    auftrag = partner.prognose("eg-aa", TAG, anfragen=False)
    assert partner.handelsposition(auftrag) == {
        "deliveryDate": TAG.isoformat(), "type": "DEMAND", "quantityKwh": 476.265,
    }
    assert anfragen == [("POST", "/v1/forecasts"), ("GET", f"/v1/forecasts/{nummer}")]


def test_ait_daten_von_d_minus_eins_werden_abgewiesen(monkeypatch):
    monkeypatch.setattr(partner, "partner_client", lambda _: httpx.Client(
        base_url="http://test/", transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=ergebnis(1, "2026-10-25"))
        ),
    ))
    with pytest.raises(ValueError, match="Stichtag"):
        partner.prognose("eg-aa", TAG, anfragen=False)


@pytest.mark.parametrize("netto,position", [(0, None), (18.2, "OFFER")])
def test_vorzeichen_bestimmt_die_position(netto, position):
    abgeleitet = partner.handelsposition(partner.ForecastAuftrag.model_validate(ergebnis(netto)))
    assert (abgeleitet["type"] if abgeleitet else None) == position


def test_imc_versand_bleibt_auf_lokalen_testmarkt_beschraenkt(monkeypatch):
    monkeypatch.delenv("EG_PARTNER_TEST", raising=False)
    client = Mock()
    monkeypatch.setattr(partner, "partner_client", client)
    with pytest.raises(HTTPException) as fehler:
        partner.sende_testposition(partner.ForecastAuftrag.model_validate(ergebnis(-1)))
    assert fehler.value.status_code == 403
    client.assert_not_called()


@pytest.mark.parametrize(("fall", "status"), [
    ("vollstaendig", "vollstaendig"), ("luecke", "unvollstaendig"),
    ("fehlender_tag", "nicht_importiert"), ("datenbankfehler", "abruf_fehler"),
    ("ausstehende_prognose", None),
])
def test_dashboard_vergleicht_prognose_mit_dem_gleichen_liefertag(monkeypatch, fall, status):
    daten = ergebnis(-476.265)
    if fall == "ausstehende_prognose":
        daten.update(status="PENDING", result=None)
    monkeypatch.setattr(main, "prognose", Mock(return_value=partner.ForecastAuftrag.model_validate(daten)))
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    register = [
        (TAG, GESAMTVERBRAUCH, Decimal("1438.391"), 0, True),
        (TAG, VERBRAUCH, Decimal("800"), 0, True),
        (TAG, ANGEBOT, Decimal("950.966"), 0, True),
        (TAG, UEBERSCHUSS, Decimal("150.966"), 0, True),
    ]
    testregister = {"luecke": register[:-1], "fehlender_tag": []}
    abfrage = Mock(
        return_value=testregister.get(fall, register),
        side_effect=psycopg.OperationalError if fall == "datenbankfehler" else None,
    )
    monkeypatch.setattr(tagessummen_db, "lade_register", abfrage)
    with TestClient(main.app, base_url="http://localhost", client=("127.0.0.1", 50000)) as http:
        antwort = http.get("/dashboard/api/prognose", params={"datum": TAG.isoformat()})

    assert antwort.status_code == 200
    ergebnis_daten = antwort.json()
    vergleich = ergebnis_daten["ist_vergleich"]
    if status is None:
        assert vergleich is None and ergebnis_daten["position"] is None
        abfrage.assert_not_called()
        return
    abfrage.assert_called_once_with("eg-aa", TAG, TAG)
    assert ergebnis_daten["position"]["quantityKwh"] == 476.265
    if status == "vollstaendig":
        assert vergleich == {
            "status": status, "ist_kwh": -487.425, "ist_position": "DEMAND",
            "differenz_kwh": -11.160, "absolute_abweichung_kwh": 11.160,
        }
    else:
        assert vergleich == {"status": status}

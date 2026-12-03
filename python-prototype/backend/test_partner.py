import datetime as dt
from unittest.mock import Mock

import httpx
import pytest
from fastapi import HTTPException

import partner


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

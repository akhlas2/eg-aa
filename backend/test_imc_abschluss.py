import datetime as dt
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

import local_partner_test
import main
import partner

TAG = dt.date(2026, 10, 26)
AKTION = {"X-EG-AA-Action": "1"}
POSITION = {
    "id": str(uuid4()), "energyCommunityId": str(partner.LOKALE_IMC_EG), "deliveryDate": str(TAG),
    "intervalStart": None, "type": "DEMAND", "quantityKwh": 100, "status": "PROCESSED",
}
GESCHAEFT = {
    "id": str(uuid4()), "energyCommunityId": str(partner.LOKALE_IMC_EG), "deliveryDate": str(TAG),
    "intervalStart": None, "positionId": POSITION["id"], "direction": "PLATFORM_SELLS", "fromReserve": False,
    "quantityKwh": 80, "priceEurPerKwh": 0.14, "amountEur": 11.20, "createdAt": "2026-10-25T18:00:00Z",
}


@pytest.fixture
def verbinde_testmarkt(monkeypatch):
    schluessel = {"X-API-Key": "lokaler-test"}
    monkeypatch.setattr(local_partner_test, "positionen", {})
    monkeypatch.setattr(local_partner_test, "abschluesse", {})
    monkeypatch.setenv("EG_TEST_IMC_KEY", schluessel["X-API-Key"])
    monkeypatch.setenv("EG_PARTNER_TEST", "1")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    monkeypatch.setattr(main, "API_KEY", "lokal")
    with TestClient(local_partner_test.app) as markt:
        def antwort(request):
            return markt.request(request.method, request.url.raw_path.decode(),
                                 headers=request.headers, content=request.read())

        monkeypatch.setattr(partner, "partner_client", lambda _: httpx.Client(
            base_url="http://test/imc/", headers=schluessel, transport=httpx.MockTransport(antwort),
        ))
        yield markt, schluessel


def test_imc_uebergang_von_offen_zu_abgerechnet(verbinde_testmarkt):
    markt, schluessel = verbinde_testmarkt
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as dashboard:
        url = f"/dashboard/api/testmarkt/abschluss?datum={TAG}"
        assert dashboard.post(url).status_code == 403
        assert dashboard.post(url, headers=AKTION).status_code == 409
        position = markt.post("/imc/positions", json={
            "deliveryDate": str(TAG), "type": "DEMAND", "quantityKwh": 100,
        }, headers={**schluessel, "Idempotency-Key": str(uuid4())}).raise_for_status().json()
        assert partner.lade_imc_tagesabschluss(TAG).status == "markt_offen"
        assert dashboard.post(url, headers=AKTION).status_code == 204
        assert dashboard.post(url, headers=AKTION).status_code == 204

    abschluss = partner.lade_imc_tagesabschluss(TAG)
    assert abschluss == partner.lade_imc_tagesabschluss(TAG)
    assert abschluss.status == "abgeschlossen"
    assert str(abschluss.position.id) == position["id"]
    (geschaeft,) = abschluss.geschaefte
    assert geschaeft.amountEur == Decimal("14.00")


@pytest.mark.parametrize(("fall", "status"), [
    ("kein_markt", "kein_markt"), ("fehler", "markt_fehler"),
    ("keine_position", "keine_position"), ("kein_geschaeft", "abgeschlossen"),
])
def test_imc_status_und_leere_ergebnisse(monkeypatch, fall, status):
    def antwort(request):
        if request.url.path.endswith("/trades"):
            assert fall == "kein_geschaeft"
            assert request.url.params["positionId"] == POSITION["id"]
            return httpx.Response(200, json=[])
        if request.url.path.endswith("/positions"):
            assert request.url.params["energyCommunityId"] == str(partner.LOKALE_IMC_EG)
            assert request.url.params["deliveryDate"] == str(TAG)
            return httpx.Response(200, json=[] if fall == "keine_position" else [POSITION])
        if fall == "kein_markt":
            return httpx.Response(404)
        return httpx.Response(200, json={"status": "FAILED" if fall == "fehler" else "SETTLED",
                                        "deliveryDate": str(TAG), "resolution": "DAY"})

    monkeypatch.setenv("EG_PARTNER_TEST", "1")
    monkeypatch.setattr(partner, "partner_client", lambda _: httpx.Client(
        base_url="http://test/", transport=httpx.MockTransport(antwort),
    ))
    assert partner.lade_imc_tagesabschluss(TAG).status == status


@pytest.mark.parametrize("aenderung", [
    {"positionId": str(uuid4())},
    {"energyCommunityId": str(uuid4())},
    {"quantityKwh": 120, "amountEur": 16.80},
])
def test_imc_uebernimmt_nur_gueltige_geschaefte_zur_eigenen_position(monkeypatch, aenderung):
    def antwort(request):
        if request.url.path.endswith("/trades"):
            return httpx.Response(200, json=[{**GESCHAEFT, **aenderung}])
        if request.url.path.endswith("/positions"):
            return httpx.Response(200, json=[POSITION])
        return httpx.Response(200, json={"status": "SETTLED", "deliveryDate": str(TAG), "resolution": "DAY"})

    monkeypatch.setenv("EG_PARTNER_TEST", "1")
    monkeypatch.setattr(partner, "partner_client", lambda _: httpx.Client(
        base_url="http://test/", transport=httpx.MockTransport(antwort),
    ))
    with pytest.raises(ValueError):
        partner.lade_imc_tagesabschluss(TAG)

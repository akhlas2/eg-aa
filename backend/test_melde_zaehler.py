import datetime as dt
import json
from urllib.parse import parse_qs

import httpx
import pytest

from melde_zaehler import Meldefehler, MeterReporter, main, speicherplan

LADEPUNKT = "AT009998" + "0" * 24 + "1"
ENTLADEPUNKT = "AT009998" + "0" * 24 + "2"
ADAPTER = "https://adapter-eg-aa.machasing.com/eg-aa"
TOKEN_URL = "https://identity.example.test/token"


@pytest.mark.parametrize(("tag", "intervalle"), [
    (dt.date(2026, 12, 4), 96), (dt.date(2026, 3, 29), 92), (dt.date(2026, 10, 25), 100),
])
def test_speicherplan_erzeugt_vollstaendige_utc_intervalle(tag, intervalle):
    _, meldung = speicherplan(tag, LADEPUNKT, ENTLADEPUNKT)
    for reihe, erwartet in zip(meldung["readings"], (1.0, 0.8), strict=True):
        werte = reihe["values"]
        assert len(werte) == intervalle
        assert sum(wert["kWh"] for wert in werte) == erwartet
        assert all(wert["to"] == naechster["from"] for wert, naechster in zip(werte, werte[1:]))
    if intervalle == 96:
        ladezeiten = [wert["from"] for wert in meldung["readings"][0]["values"] if wert["kWh"]]
        assert ladezeiten == ["2026-12-04T11:00:00Z"]


def test_lokaler_plan_verwendet_keinen_http_client(monkeypatch, capsys):
    def unerwartet(*args, **kwargs):
        pytest.fail("Der lokale Plan benötigt keinen HTTP-Client")

    monkeypatch.setattr(httpx, "Client", unerwartet)
    main(["plan", "2026-12-04", "--ladepunkt", LADEPUNKT, "--entladepunkt", ENTLADEPUNKT])
    assert capsys.readouterr().out.count("96 Intervalle") == 2
    with pytest.raises(ValueError, match="Zählpunktnummern"):
        speicherplan(dt.date(2026, 12, 4), "AT004000" + "0" * 25, ENTLADEPUNKT)


def test_adapter_abfolge_und_fachstatus_trotz_http_200():
    punkte, messwerte = speicherplan(dt.date(2026, 12, 4), LADEPUNKT, ENTLADEPUNKT)
    besuchte_routen = []

    def antwort(request):
        assert request.method == "POST"
        if str(request.url) == TOKEN_URL:
            parameter = parse_qs(request.content.decode())
            assert parameter["acr_values"] == ["tenant:eg-aa"]
            assert parameter["scope"] == ["octo_api"]
            assert parameter["grant_type"] == ["client_credentials"]
            return httpx.Response(200, json={"access_token": "simuliertes-token"})
        assert request.headers["Authorization"] == "Bearer simuliertes-token"
        route = request.url.path.removeprefix("/eg-aa/")
        besuchte_routen.append(route)
        gesendet = json.loads(request.content)
        if route == "registerMeteringPoint":
            assert gesendet in punkte
            return httpx.Response(200, json={"status": "ok", "created": False})
        if route == "communityBalance":
            assert gesendet == {"slots": 4, "meteringPoints": [LADEPUNKT, ENTLADEPUNKT]}
            return httpx.Response(200, json={"status": "ok", "slots": []})
        assert route == "meterReadings"
        assert gesendet == messwerte
        if besuchte_routen.count(route) == 1:
            return httpx.Response(200, json={"status": "ok"})
        return httpx.Response(200, json={"status": "partial", "errors": [{"code": "DAY_FROZEN"}]})

    with httpx.Client(transport=httpx.MockTransport(antwort)) as http:
        reporter = MeterReporter(http, ADAPTER, TOKEN_URL, "simuliert", "dummy-secret")
        for punkt in punkte:
            assert reporter.adapter_aufrufen("registerMeteringPoint", punkt)["created"] is False
        assert reporter.adapter_aufrufen("meterReadings", messwerte)["status"] == "ok"
        assert reporter.adapter_aufrufen(
            "communityBalance", {"slots": 4, "meteringPoints": [LADEPUNKT, ENTLADEPUNKT]},
        )["status"] == "ok"
        with pytest.raises(Meldefehler, match="Meldeschluss"):
            reporter.adapter_aufrufen("meterReadings", messwerte)
    assert besuchte_routen == ["registerMeteringPoint"] * 2 + ["meterReadings", "communityBalance", "meterReadings"]


@pytest.mark.parametrize(("mandant", "rolle", "status"), [
    ("eg-aa", "MeterReporter", 200),
    ("eg-aa", "StreamDataReader", 403),
    ("eg-bb", "MeterReporter", 403),
    (None, None, 401),
])
def test_lokaler_lesetest_fuers_meldekonto(mandant, rolle, status, monkeypatch, capsys):
    """Der simulierte Adapter wendet die Zugriffsmatrix des Laborvertrags an."""
    aufrufe = []

    def antwort(request):
        if str(request.url) == TOKEN_URL:
            return httpx.Response(200, json={"access_token": "simuliertes-token"})
        aufrufe.append(request.url.path)
        assert request.url.path == "/eg-aa/communityBalance"
        assert json.loads(request.content) == {"slots": 1}
        if request.headers.get("Authorization") != "Bearer simuliertes-token" or mandant is None:
            return httpx.Response(401)
        if mandant != "eg-aa" or rolle != "MeterReporter":
            return httpx.Response(403)
        return httpx.Response(200, json={"status": "ok"})

    client = httpx.Client(transport=httpx.MockTransport(antwort))
    monkeypatch.setattr("melde_zaehler.httpx.Client", lambda **kwargs: client)
    for key, value in {
        "EG_METER_ADAPTER_URL": ADAPTER, "EG_METER_TOKEN_URL": TOKEN_URL,
        "EG_METER_CLIENT_ID": "test-client", "EG_METER_CLIENT_SECRET": "simulierter-wert",
    }.items():
        monkeypatch.setenv(key, value)
    if status == 200:
        main(["zugang"])
        assert "Zugang" in capsys.readouterr().out
    else:
        with pytest.raises(SystemExit) as fehler:
            main(["zugang"])
        assert fehler.value.code == 1
        assert f"HTTP {status}" in capsys.readouterr().err
    assert aufrufe == ["/eg-aa/communityBalance"]

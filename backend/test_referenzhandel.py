from uuid import UUID
import os
from contextlib import nullcontext
from pathlib import Path

import httpx
import pytest

import main
import referenzhandel as ref
from test_portal_oidc import schluessel, umgebung


TAG = "2026-11-21"
PFAD = "/dashboard/api/referenzhandel?datum=2026-11-20"
EG, POS = str(UUID(int=1)), str(UUID(int=2))


@pytest.fixture
def markt(umgebung, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "lade_ist_vergleich", lambda *args: {"status": "nicht_importiert"})
    cfg = tmp_path / "test.env"
    cfg.write_text(f"EG_REF_KEY=nur-test\nEG_REF_ID={EG}\nEG_REF_TESTPOSITION={POS}\n")
    monkeypatch.setattr(ref, "DATEI", cfg)
    daten = {
        "/me": {"role": "ENERGY_COMMUNITY", "energyCommunity": {
            "id": EG, "communityCode": "eg-aa", "status": "ACTIVE", "email": "privat"}},
        "/markets/2026-11-20": {"deliveryDate": "2026-11-20", "resolution": "DAY",
                                "status": "OPEN", "closesAt": "2027-01-31T17:00:00Z"},
        "/positions": [{"id": POS, "energyCommunityId": EG, "deliveryDate": "2026-11-20",
                        "intervalStart": None, "status": "OPEN", "type": "OFFER", "quantityKwh": 95}],
    }
    aufrufe = []

    def antwort(request):
        if request.method != "GET":
            return daten["schreiben"](request)
        assert request.url.host == "referenz-handel.machasing.com"
        assert request.headers["X-API-Key"] == "nur-test"
        aufrufe.append(request.url.path)
        if request.url.path == "/positions":
            assert request.url.params["deliveryDate"] in ("2026-11-20", TAG, "2027-03-15")
        wert = daten[request.url.path]
        if isinstance(wert, int):
            return httpx.Response(wert, text="privat")
        return httpx.Response(200, json=wert)

    original = httpx.Client
    monkeypatch.setattr(ref.httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(antwort), **kw))
    return (*umgebung, daten, aufrufe)


def test_nur_admin_und_freigegebene_tage(markt):
    client, anmelden, _, aufrufe = markt
    assert client.get(PFAD).status_code == 403
    assert client.get(PFAD[:-2] + "31").status_code == 422
    assert client.post(PFAD).status_code == 405
    assert client.get(PFAD, headers={"Host": "eg-aa-portal.machasing.com"}).status_code == 404
    assert anmelden({"role": "EnergyCommunityReporting"})[0].status_code == 303
    assert client.get(PFAD).status_code == 403
    assert not aufrufe


def test_angebot_und_leerer_markt(markt):
    client, anmelden, daten, aufrufe = markt
    anmelden()
    r = client.get(PFAD)
    assert r.status_code == 200 and r.json()["manueller_test"]
    assert float(r.json()["position"]["quantityKwh"]) == 95
    assert aufrufe == list(daten)
    assert all(wert not in r.text for wert in ("nur-test", "privat", EG))
    daten["/positions"] = []
    assert client.get(PFAD).json()["position"] is None


@pytest.mark.parametrize("fall", ["eg", "datum", "doppelt", "inaktiv", 401, 302])
def test_unpassende_antwort_abweisen(markt, fall):
    client, anmelden, daten, _ = markt
    anmelden()
    if fall == "eg":
        daten["/positions"][0]["energyCommunityId"] = POS
    elif fall == "datum":
        daten["/markets/2026-11-20"]["deliveryDate"] = "2026-11-21"
    elif fall == "doppelt":
        daten["/positions"] *= 2
    elif fall == "inaktiv":
        daten["/me"]["energyCommunity"]["status"] = "SUSPENDED"
    else:
        daten["/me"] = fall
    r = client.get(PFAD)
    assert r.status_code == 502 and "privat" not in r.text


WRITE = "/dashboard/api/referenzhandel/position?datum=" + TAG
HEAD = {"Origin": "http://localhost:8000", "X-EG-AA-Action": "1"}
NEU = {"aktion": "neu", "bestaetigt": True, "type": "OFFER", "quantityKwh": "12.345",
       "priceExpectationEurPerKwh": "0.12345"}


@pytest.fixture
def journal(monkeypatch):
    if os.getenv("EG_M4_POSTGRES_TEST") != "1":
        pytest.skip("Lokales PostgreSQL mit EG_M4_POSTGRES_TEST=1 aktivieren")
    with ref.verbinde_tagessummen() as db:
        db.execute("SET search_path TO pg_temp")
        schema = (Path(__file__).parents[1] / "scripts/handelsjournal.sql").read_text()
        db.execute(schema.replace("CREATE TABLE", "CREATE TEMP TABLE"))
        db.commit()
        monkeypatch.setattr(ref, "verbinde_tagessummen", lambda: nullcontext(db))
        yield db


@pytest.fixture
def handel(markt, journal):
    client, anmelden, daten, _ = markt
    anmelden()
    daten["/markets/" + TAG] = dict(daten["/markets/2026-11-20"], deliveryDate=TAG,
                                         closesAt="2099-01-01T00:00:00Z")
    daten["/positions"] = []
    writes = []

    def schreiben(request):
        writes.append(request)
        if request.method == "POST":
            assert request.url.path == "/positions"
            UUID(request.headers["Idempotency-Key"])
            daten["/positions"].append(dict(id=str(UUID(int=3)), energyCommunityId=EG,
                                            intervalStart=None, status="OPEN", **ref.json.loads(request.content)))
        else:
            assert request.url.path == "/positions/" + str(UUID(int=3))
            if request.method == "PUT":
                daten["/positions"][0].pop("priceExpectationEurPerKwh", None)
                daten["/positions"][0].update(ref.json.loads(request.content))
            else:
                assert request.method == "DELETE"
                daten["/positions"][0]["status"] = "CANCELLED"
        return httpx.Response(201 if request.method == "POST" else 200, json=daten["/positions"][0])

    daten["schreiben"] = schreiben
    return client, daten, writes


def test_verwalten(handel):
    client, daten, writes = handel
    def stand():
        return client.get(PFAD[:-2] + "21").json()["position"]
    def post(body):
        return client.post(WRITE, headers=HEAD, json=body)
    assert post(NEU).status_code == 200
    assert post(NEU).status_code == 409
    alt = stand()
    assert alt["priceExpectationEurPerKwh"] == 0.12345
    assert post(dict(NEU, aktion="aendern", vorher=alt, quantityKwh=3, priceExpectationEurPerKwh=None)).status_code == 200
    assert stand()["priceExpectationEurPerKwh"] is None
    storno = dict(aktion="storno", vorher=alt, bestaetigt=True)
    assert post(storno).status_code == 409
    assert post(dict(storno, vorher=stand())).json()["status"] == "CANCELLED"
    assert post(NEU).status_code == 409
    assert [r.method for r in writes] == ["POST", "PUT", "DELETE"]
    with ref.verbinde_tagessummen() as db:
        assert db.execute("SELECT id,body FROM handelsauftraege WHERE methode='POST' AND position IS NOT NULL").fetchone() == (
            writes[0].headers["Idempotency-Key"], writes[0].content.decode())


def test_sperren(handel):
    client, daten, writes = handel
    assert client.post(WRITE, json=NEU).status_code == 403
    assert client.post(WRITE[:-2]+"20", headers=HEAD, json=NEU).status_code == 422
    for falsch in [dict(type="DEMAND"), dict(quantityKwh=0), dict(quantityKwh=0.0001),
                   dict(priceExpectationEurPerKwh=101), dict(bestaetigt=False)]:
        assert client.post(WRITE, headers=HEAD, json=dict(NEU, **falsch)).status_code == 422
    daten["/markets/" + TAG]["closesAt"] = "2020-01-01T00:00:00Z"
    assert client.post(WRITE, headers=HEAD, json=NEU).status_code == 409
    assert not writes


def test_wiederholung(handel):
    client, daten, writes = handel
    original = daten["schreiben"]
    def timeout(req):
        writes.append(req)
        raise httpx.ReadTimeout("test")
    daten["schreiben"] = timeout
    bedarf = dict(NEU, type="DEMAND", priceExpectationEurPerKwh=None)
    assert client.post(WRITE, headers=HEAD, json=bedarf).status_code == 502
    daten["schreiben"] = original
    assert client.post(WRITE, headers=HEAD, json=NEU).status_code == 409
    assert client.post(WRITE, headers=HEAD, json=bedarf).status_code == 200
    assert writes[0].headers["Idempotency-Key"] == writes[1].headers["Idempotency-Key"]
    assert writes[0].content == writes[1].content


LESEN = PFAD[:-2] + "21"


@pytest.fixture
def abgeschlossen(handel):
    client, daten, _ = handel
    basis = "/markets/" + TAG
    daten[basis].update(status="SETTLED", prices=dict(deliveryDate=TAG, buyPriceEurPerKwh=0.1,
                         sellPriceEurPerKwh=0.14, reservePriceEurPerKwh=0.2))
    gemeinsam = dict(energyCommunityId=EG, deliveryDate=TAG, intervalStart=None)
    pid = str(UUID(int=3))
    pos = dict(**gemeinsam, id=pid, quantityKwh=120, type="DEMAND", status="PROCESSED")
    daten["/positions"] = [pos]
    z = dict(**gemeinsam, positionId=pid, requestedKwh=120, allocatedKwh=120, type="DEMAND", reason="FULLY_ALLOCATED")
    daten[basis+"/allocations"] = [z]
    trades = [dict(**gemeinsam, positionId=pid, id=str(UUID(int=i)), fromReserve=i==5,
                   direction="PLATFORM_SELLS", quantityKwh=q, priceEurPerKwh=0.14,
                   amountEur=b, createdAt="2027-01-31T18:00:00Z") for i,q,b in [(4,100,14),(5,20,2.8)]]
    daten[basis+"/trades"] = trades
    return client, pos, z, trades


def test_reserve_einmal_und_mitglieder(abgeschlossen, monkeypatch):
    from marktabrechnung import ordne_imc_abschluss_zu
    client, pos, z, trades = abgeschlossen
    for _ in range(2):
        r = client.get(LESEN)
        assert r.status_code == 200 and EG not in r.text
        assert float(r.json()["abschluss"]["betrag_eur"]) == 16.8
    with ref.verbinde_tagessummen() as db:
        assert db.execute("SELECT COUNT(*) FROM handelsbuchungen").fetchone() == (2,)
    monkeypatch.setattr(main, "token", lambda: "test")
    for name in ("TENANT", "CLIENT_ID", "CLIENT_SECRET"):
        monkeypatch.setattr(main, name, "eg-aa" if name == "TENANT" else "test")
    def grund(datum, *args, imc_abschluss):
        kunden = [{"kundennummer": str(i), "markt_basis_kwh": i} for i in (1, 2)]
        return {"marktabrechnung": ordne_imc_abschluss_zu(datum, imc_abschluss, kunden, False)}
    monkeypatch.setattr(main, "lade_grundabrechnung", grund)
    pfad = "/dashboard/api/grundabrechnung?markt_referenz=true&datum=2026-11-"
    assert client.get(pfad+"20").status_code == 422
    markt = client.get(pfad+"21").json()["marktabrechnung"]
    assert markt["modus"] == "referenz"
    assert markt["positionsvergleich"]["status"] == "nicht_importiert"
    assert [float(a["betrag_eur"]) for a in markt["anteile"]] == [5.6, 11.2]
    trades[0]["id"] = str(UUID(int=10))
    assert client.get(LESEN).status_code == 409


@pytest.mark.parametrize("menge", [0, 60])
def test_angebot_zuteilung(abgeschlossen, menge):
    client, pos, z, trades = abgeschlossen
    pos["type"] = z["type"] = "OFFER"
    z.update(allocatedKwh=menge, reason="PARTIALLY_ALLOCATED" if menge else "NOT_ALLOCATED")
    trades[0].update(direction="PLATFORM_BUYS", priceEurPerKwh=0.1, quantityKwh=60, amountEur=6)
    del trades[1 if menge else 0:]
    a = client.get(LESEN).json()["abschluss"]
    assert float(a["zugeteilt_kwh"]) == menge and float(a["betrag_eur"]) == menge/10


@pytest.mark.parametrize("fall", ["menge", "eg", "doppelt", "preis", "betrag", "position"])
def test_widerspruch_ohne_speicherung(abgeschlossen, fall):
    client, pos, z, trades = abgeschlossen
    if fall == "menge":
        z["allocatedKwh"] = 119
    elif fall == "eg":
        z["energyCommunityId"] = POS
    elif fall == "doppelt":
        trades[1]["id"] = trades[0]["id"]
    elif fall == "preis":
        trades[1].update(priceEurPerKwh=0.2, amountEur=4)
    elif fall == "betrag":
        trades[0]["amountEur"] = 15
    else:
        trades[1]["positionId"] = POS
    assert client.get(LESEN).status_code == 502
    with ref.verbinde_tagessummen() as db:
        assert db.execute("SELECT count(*) FROM handelszuteilungen").fetchone() == (0,)


def test_freier_liefertag(handel):
    client, daten, writes = handel
    tag = "2027-03-15"
    pfad = "/markets/" + tag
    lesen = LESEN.replace(TAG, tag)
    schreiben = WRITE.replace(TAG, tag)
    daten[pfad] = 404
    assert client.get(lesen).status_code == 404
    assert client.post(schreiben, headers=HEAD, json=NEU).status_code == 404
    daten[pfad] = dict(daten["/markets/" + TAG], deliveryDate=tag)
    for status in ("CLOSED", "FAILED", "SETTLED"):
        daten[pfad]["status"] = status
        assert client.get(lesen).json()["markt"]["status"] == status
        assert client.post(schreiben, headers=HEAD, json=NEU).status_code == 409
    assert not writes
    daten[pfad]["status"] = "OPEN"
    assert client.post(schreiben, headers=HEAD, json=NEU).status_code == 200
    assert client.get(lesen).json()["position"]["deliveryDate"] == tag
    with ref.verbinde_tagessummen() as db:
        assert db.execute("SELECT tag FROM handelsauftraege").fetchone() == (tag,)


@pytest.mark.parametrize("umgebung", ["https://eg-aa-portal.machasing.com"], indirect=True)
def test_fh_handel(handel, monkeypatch):
    client, daten, writes = handel
    monkeypatch.setattr(ref, "FH", True)
    for k, v in dict(EG_KUNDENLOGIN="fh", EG_PARTNER_TEST="0", EG_POSTGRES_HOST="eg-aa-postgres",
                     EG_POSTGRES_PORT="5432").items():
        monkeypatch.setenv(k, v)
    assert client.get(LESEN).status_code == 200
    assert client.get(LESEN, headers={"Host": "eg-aa-backend.machasing.com"}).status_code == 404
    assert client.post(WRITE, headers=HEAD, json=NEU).status_code == 403
    assert client.post(WRITE, headers=dict(HEAD, Origin=ref.PORTAL), json=NEU).status_code == 200
    assert len(writes) == 1
    client.cookies.clear()
    assert client.get(LESEN).status_code == 403


@pytest.mark.parametrize("art,menge,netto", [("OFFER", 95, 95), ("DEMAND", 120, -120)])
def test_offene_position_gegen_ist(markt, monkeypatch, art, menge, netto):
    client, anmelden, daten, _ = markt
    anmelden()
    daten["/positions"][0].update(type=art, quantityKwh=menge)
    def vergleich(tenant, datum, wert):
        assert tenant == "eg-aa" and datum.isoformat() == "2026-11-20" and wert == netto
        return {"status": "vollstaendig", "differenz_kwh": -150 - netto}
    monkeypatch.setattr(main, "lade_ist_vergleich", vergleich)
    r = client.get(PFAD).json()
    assert r["positionsnetto_kwh"] == netto
    assert r["positionsvergleich"]["differenz_kwh"] == -150 - netto
    daten["/positions"][0]["status"] = "CANCELLED"
    assert "positionsvergleich" not in client.get(PFAD).json()
    daten["/positions"] = []
    assert "positionsvergleich" not in client.get(PFAD).json()

from dataclasses import replace
import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import kunden_lokal as kunden
import main
import portal_oidc as portal

ORIGIN = "http://localhost:8000"
HEADERS = {"Origin": ORIGIN, "X-EG-AA-Action": "1"}
LOGIN = {"nummer": "101", "passwort": "ausschliesslich-test"}
TAG = "/dashboard/api/mein-tag?datum=2026-12-10"


@pytest.fixture
def client(monkeypatch):
    for key, value in {
        "OIDC_CLIENT_ID": "eg-aa-portal", "OIDC_ISSUER": portal.ISSUER,
        "OIDC_SECRET": "nur-test", "OIDC_TENANT": "eg-aa", "OCTO_TENANT": "eg-aa",
        "OIDC_SCOPE": "openid profile email role", "EG_KUNDENLOGIN": "1",
        "OIDC_POST_LOGOUT_REDIRECT_URI": ORIGIN + "/", "OIDC_REDIRECT_URI": ORIGIN + "/callback/",
        "DASHBOARD_DEV_MODE": "0", "EG_POSTGRES_HOST": "127.0.0.1", "EG_POSTGRES_PORT": "55432",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(kunden, "lokales_konto", lambda n, p: "kunde-a" if (n, p) == ("101", LOGIN["passwort"]) else None)
    monkeypatch.setattr(kunden, "token", lambda: "test")
    kunden.versuche.clear()
    with TestClient(main.app, base_url=ORIGIN, client=("127.0.0.1", 50000), follow_redirects=False) as c:
        yield c
    kunden.versuche.clear()
    portal.sitzungen.clear()


def test_kundensitzung_bleibt_auf_eigenes_konto_beschraenkt(client, monkeypatch):
    lesen = Mock(return_value={"punkte": []})
    monkeypatch.setattr(kunden, "eigener_tag", lesen)
    assert client.get(TAG).status_code == 403
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 200
    assert client.get("/auth/session").json()["rolle"] == "mitglied"
    assert client.get(TAG + "&kundennummer=102").status_code == 400
    assert client.get("/dashboard/api/grundabrechnung?datum=2026-12-10").status_code == 403
    assert client.get("/dashboard/api/messreihen").json() == {"messreihen": []}
    assert client.get(TAG).headers["cache-control"] == "no-store"
    assert lesen.call_args.args[1] == ("101", "kunde-a")
    cookie = client.cookies.get("eg_aa_portal")
    assert client.post("/auth/logout", headers=HEADERS).status_code == 303
    client.cookies.set("eg_aa_portal", cookie)
    assert client.get(TAG).status_code == 403


@pytest.mark.parametrize("fall", ["abgelaufen", "anderer_mandant"])
def test_ungueltige_kundensitzung_stoppt_vor_datenabruf(client, monkeypatch, fall):
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 200
    key = client.cookies.get("eg_aa_portal")
    sitzung = portal.sitzungen[key]
    if fall == "abgelaufen":
        portal.sitzungen[key] = replace(sitzung, ende=0)
    else:
        benutzer = replace(sitzung.benutzer, mandant="fremde-eg")
        portal.sitzungen[key] = replace(sitzung, benutzer=benutzer)

    token = Mock()
    monkeypatch.setattr(kunden, "token", token)
    for pfad in (TAG, "/dashboard/api/mein-zeitraum?datum=2026-12-10&zeitraum=jahr"):
        assert client.get(pfad).status_code == 403
    token.assert_not_called()
    if fall == "abgelaufen":
        assert key not in portal.sitzungen


def test_prozesslimit_und_freigabe_nach_einer_minute(client, monkeypatch):
    uhr = Mock()
    monkeypatch.setattr(kunden, "time", uhr)
    uhr.monotonic.return_value = 100
    for nr in range(200, 230):
        daten = {"nummer": str(nr), "passwort": "ungueltig"}
        assert client.post("/auth/kunde", json=daten, headers=HEADERS).status_code == 401
    uhr.monotonic.return_value = 159
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 429
    uhr.monotonic.return_value = 160
    uhr.time.return_value = portal.time.time()
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 200


def test_login_abgesichert(client, monkeypatch):
    assert client.post("/auth/kunde", json=LOGIN).status_code == 403
    assert client.post("/auth/kunde", json={**LOGIN, "rolle":"admin"}, headers=HEADERS).status_code == 400
    for _ in range(5):
        assert client.post("/auth/kunde", json={**LOGIN, "passwort":"falsch"}, headers=HEADERS).status_code == 401
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 429
    assert client.get(TAG).status_code == 403


@pytest.mark.parametrize("variable,wert", [
    ("EG_KUNDENLOGIN", "0"), ("DASHBOARD_DEV_MODE", "1"),
    ("OIDC_POST_LOGOUT_REDIRECT_URI", "https://eg-aa-portal.machasing.com/"),
    ("EG_POSTGRES_HOST", "eg-aa-postgres"),
])
def test_nur_lokal(client, monkeypatch, variable, wert):
    monkeypatch.setenv(variable, wert)
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 404
    assert client.get(TAG).status_code == 404
    assert client.get("/dashboard/api/mein-zeitraum?datum=2026-12-10&zeitraum=jahr").status_code == 404


@pytest.mark.parametrize("eigen,fremd", [("1", "2"), ("2", "1")])
def test_fremde_anlagen_werden_nicht_gelesen(monkeypatch, eigen, fremd):
    def liste(*items):
        return {"items": list(items), "totalCount": len(items), "pageInfo": {"hasNextPage": False}}
    def punkt(id):
        return {"rtId": id, "name": id, "meteringPointNumber": id, "parent": liste({"rtId": "haus"+id}),
                "periods": liste({"timeRange": {"from": "2026-12-06T23:00:00Z", "to": "2099-12-31T23:59:59Z"}}),
                "state": "ACTIVE", "partitionFactor": 100, "meteringDataSource": "SIMULATED"}
    def kunde(n):
        return {"rtId": n, "customerNumber": n, "facilities": liste({"rtId": "haus"+n, "name": "Haus "+n, "facilityType": "HOUSEHOLD"})}
    daten = {"energyCommunityCustomer": liste(kunde("1"), kunde("2")),
             "energyCommunityConsumer": liste(punkt("1"), punkt("2")),
             "energyCommunityProducer": liste(), "energyCommunityEnergyPrice": liste(
                 {"rtWellKnownName": "demo-energy-price-consumption", "currency": "EUR", "price": "0.18"}),
             "basicEnergyEnergyMeasurement": liste(*[
                 {"rtId": n+code, "parent": liste({"rtId":n}), "obisCode": code}
                 for n in ("1","2") for code in (kunden.VERBRAUCH,kunden.GESAMTVERBRAUCH)])}
    lesen = Mock(return_value={})
    monkeypatch.setattr(kunden, "lade_messreihe", lesen)
    abfrage = Mock(return_value={"runtime":daten})
    tag = dt.date(2026, 12, 10)
    ergebnis = kunden.eigener_tag(tag, (eigen, eigen), abfrage)
    assert [p["nummer"] for p in ergebnis["punkte"]] == [eigen]
    assert [c.args[2] for c in lesen.call_args_list] == [eigen + kunden.GESAMTVERBRAUCH, eigen + kunden.VERBRAUCH]
    assert ergebnis["verbrauch_kwh"] is ergebnis["verbrauch_eur"] is None
    profil = ergebnis["punkte"][0]["viertelstunden"]
    assert len(profil) == 96
    assert all(w["teilnahme"] and w["gesamt_kwh"] is w["anteil_kwh"] is None for w in profil)
    assert ergebnis["tarife_eur_pro_kwh"] == {"verbrauch": Decimal("0.18"), "erzeugung": None}
    assert ergebnis["anlagen"] == [{
        "name": "Haus "+eigen, "typ": "HOUSEHOLD",
        "zaehlpunkte": [{
            "name": eigen, "nummer": eigen, "richtung": "verbrauch", "status": "ACTIVE",
            "datenquelle": "SIMULATED", "teilnahmefaktor": 100,
            "erste_teilnahme": dt.date(2026, 12, 7), "am_liefertag": True,
        }],
    }]
    lesen.reset_mock()
    davor = kunden.eigener_tag(dt.date(2026, 12, 6), (eigen, eigen), abfrage)
    assert davor["punkte"] == []
    assert davor["verbrauch_eur"] is None
    assert davor["anlagen"][0]["zaehlpunkte"][0]["am_liefertag"] is False
    lesen.assert_not_called()
    with pytest.raises(HTTPException) as fehler:
        kunden.eigener_tag(tag, (eigen, fremd), abfrage)
    assert fehler.value.status_code == 403


def test_zwei_getrennte_kundensitzungen(client, monkeypatch):
    konten = {("101", "test-a"): "kunde-a", ("102", "test-b"): "kunde-b"}
    monkeypatch.setattr(kunden, "lokales_konto", lambda n, p: konten.get((n, p)))
    monkeypatch.setattr(kunden, "eigener_tag", lambda datum, konto, abfrage: {"id": konto[1]})
    with TestClient(main.app, base_url=ORIGIN, client=("127.0.0.1", 50001), follow_redirects=False) as zweiter:
        for browser, nr, pw, falsch in [(client, "101", "test-a", "test-b"), (zweiter, "102", "test-b", "test-a")]:
            assert browser.post("/auth/kunde", json={"nummer": nr, "passwort": falsch}, headers=HEADERS).status_code == 401
            assert browser.get(TAG).status_code == 403
            assert browser.post("/auth/kunde", json={"nummer": nr, "passwort": pw}, headers=HEADERS).status_code == 200
        for browser, konto, fremd in [(client, "kunde-a", "102"), (zweiter, "kunde-b", "101")]:
            assert browser.get(TAG).json() == {"id": konto}
            assert browser.get(TAG + "&kundennummer=" + fremd).status_code == 400
            assert browser.get("/dashboard/api/grundabrechnung?datum=2026-12-10").status_code == 403
        assert client.post("/auth/logout", headers=HEADERS).status_code == 303
        assert client.get(TAG).status_code == 403
        assert zweiter.get(TAG).json() == {"id": "kunde-b"}


def test_startpasswort_genuegt_und_aenderung_ist_freiwillig(client, monkeypatch):
    monkeypatch.setattr(kunden, "eigener_tag", lambda datum, konto, abfrage: {"nr": konto[0]})
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 200
    assert client.get(TAG).json() == {"nr": "101"}
    assert client.get("/dashboard/api/messreihen").json() == {"messreihen": []}
    assert client.get("/dashboard/api/kundenkonten").status_code == 403
    wechsel = "/auth/kunde/passwort"
    eingabe = {"bisher": LOGIN["passwort"], "neu": "zu kurz", "bestaetigung": "zu kurz"}
    assert client.post(wechsel, json=eingabe, headers={**HEADERS, "Origin": "https://example.org"}).status_code == 403
    antwort = client.post(wechsel, json=eingabe, headers=HEADERS)
    assert antwort.status_code == 400
    assert LOGIN["passwort"] not in antwort.text and eingabe["neu"] not in antwort.text
    assert client.get(TAG).json() == {"nr": "101"}
    assert client.post("/auth/logout", headers=HEADERS).status_code == 303
    assert not client.get("/auth/session").json()["kundenkonto"]


@pytest.mark.parametrize("tag,anzahl", [(dt.date(2026, 3, 29), 92), (dt.date(2026, 10, 25), 100),
                                       (dt.date(2026, 12, 10), 96)])
def test_eigene_viertelstunden_wiener_liefertag(tag, anzahl):
    von, bis = kunden.tagesfenster(tag)
    zeiten = {von + i * kunden.VIERTELSTUNDE for i in range(1, anzahl + 1)}
    reihen = [{t: (Decimal(menge), "L1") for t in zeiten} for menge in ("1.5", "1.1", "0.3")]
    profil = kunden.eigene_viertelstunden(zeiten, zeiten, reihen)
    assert len(profil) == anzahl
    assert [w["beginn"] for w in profil] == sorted(t - kunden.VIERTELSTUNDE for t in zeiten)
    assert profil[0]["beginn"] == von and profil[-1]["beginn"] == bis - kunden.VIERTELSTUNDE
    assert all(w["gesamt_kwh"] == Decimal("1.5") and w["anteil_kwh"] == Decimal("0.8") for w in profil)
    for feld, register in (("gesamt", reihen[:1]), ("anteil", reihen[1:])):
        assert sum(w[feld + "_kwh"] for w in profil) == kunden.summiere_intervalle(zeiten, register)["kwh"]


def test_profil_unterscheidet_null_luecken_und_inaktive_zeiten():
    von, _ = kunden.tagesfenster(dt.date(2026, 12, 10))
    a, b, c, d = [von + i * kunden.VIERTELSTUNDE for i in range(1, 5)]
    gesamt = {zeit: (Decimal("1"), "L2") for zeit in (a, b, c, d)}
    anteil = {a: (Decimal("0.7"), "L1"), b: (Decimal("0"), "L1"), c: (Decimal("0.5"), "L3")}
    profil = kunden.eigene_viertelstunden({a, b, c, d}, {b, c, d}, [gesamt, anteil])
    assert [w["teilnahme"] for w in profil] == [False, True, True, True]
    assert [w["gesamt_kwh"] for w in profil] == [None, 1, 1, 1]
    assert [w["anteil_kwh"] for w in profil] == [None, 0, None, None]


def test_zeitraum_nur_aus_kundensitzung(client, monkeypatch):
    pfad = "/dashboard/api/mein-zeitraum?datum=2026-12-10&zeitraum=monat"
    anlagen = Mock(return_value=({}, {"eigen"}))
    lesen = Mock(return_value={"teilnahmetage": 1})
    monkeypatch.setattr(kunden, "eigene_anlagen", anlagen)
    monkeypatch.setattr(kunden, "eigener_zeitraum", lesen)
    assert client.get(pfad).status_code == 403
    assert client.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 200
    for parameter in ("kundennummer=102", "anker=2", "zeitraum=jahr", "datum=2026-12-01"):
        assert client.get(pfad + "&" + parameter).status_code == 400
    assert client.get(pfad.replace("monat", "woche")).status_code == 422
    lesen.assert_not_called()
    antwort = client.get(pfad)
    assert antwort.status_code == 200 and antwort.headers["cache-control"] == "no-store"
    assert anlagen.call_args.args[0] == ("101", "kunde-a")
    assert lesen.call_args.args[4] == {"eigen"}
    assert client.post("/auth/logout", headers=HEADERS).status_code == 303
    assert client.get(pfad).status_code == 403


def test_fh_ingress_host_und_origin(client, monkeypatch):
    host = "https://eg-aa-portal.machasing.com"
    for key, value in {
        "OIDC_POST_LOGOUT_REDIRECT_URI": host + "/", "OIDC_REDIRECT_URI": host + "/callback/",
        "EG_POSTGRES_HOST": "eg-aa-postgres", "EG_POSTGRES_PORT": "5432",
        "EG_PARTNER_TEST": "0", "EG_KUNDENLOGIN": "fh",
    }.items():
        monkeypatch.setenv(key, value)
    assert not client.get("/auth/session").json()["kundenlogin"]
    with TestClient(main.app, base_url=host, client=("10.0.0.1", 50001), follow_redirects=False) as fh:
        assert fh.get("/auth/session").json()["kundenlogin"]
        assert fh.post("/auth/kunde", json=LOGIN, headers=HEADERS).status_code == 403
        assert fh.get(TAG).status_code == 403
        for extra in ({"x-forwarded-proto": "http"}, {"host": "eg-aa-backend.machasing.com"},
                      {"authorization": "Bearer test"}, {"x-api-key": "test"}):
            assert fh.get(TAG, headers=extra).status_code == 404
        for key, falsch in (("EG_POSTGRES_HOST", "127.0.0.1"), ("EG_KUNDENLOGIN", "1"),
                             ("EG_PARTNER_TEST", "1"), ("DASHBOARD_DEV_MODE", "1")):
            with monkeypatch.context() as m:
                m.setenv(key, falsch)
                assert fh.get(TAG).status_code == 404
        antwort = fh.post("/auth/kunde", json=LOGIN, headers={**HEADERS, "Origin": host})
        assert antwort.status_code == 200
        cookie = next(c for c in antwort.headers.get_list("set-cookie") if c.startswith("__Host-eg_aa_portal="))
        assert all(w in cookie.lower() for w in ("secure", "httponly", "samesite=lax", "path=/"))
        assert "domain=" not in cookie.lower()
        assert fh.get("/dashboard/api/kundenkonten").status_code == 403
        assert fh.post("/auth/logout", headers={"Origin": host}).status_code == 303
        assert fh.get(TAG).status_code == 403


def test_fehlversuche_bleiben_pro_konto_getrennt(client):
    def login(nr):
        return client.post("/auth/kunde", json={**LOGIN, "nummer": nr}, headers=HEADERS).status_code
    assert [login("102") for _ in range(5)] == [401] * 5
    assert login("101") == 200
    assert client.post("/auth/logout", headers=HEADERS).status_code == 303
    assert login("102") == 429


def test_sperrliste_bei_generierung(monkeypatch):
    assert kunden.zu_haeufig("  123456789012345 ")
    assert kunden.zu_haeufig("a" * 24)
    zufall = Mock(side_effect=["123456789012345", "EinNurImTestErzeugterWert"])
    monkeypatch.setattr(kunden.secrets, "token_urlsafe", zufall)
    assert kunden.startpasswort() == "EinNurImTestErzeugterWert"
    assert zufall.call_count == 2

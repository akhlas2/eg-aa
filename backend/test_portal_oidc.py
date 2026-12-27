import json
import logging
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

import main
import portal_oidc as portal


@pytest.fixture(scope="module")
def schluessel():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def umgebung(monkeypatch, schluessel, tmp_path, request):
    portal_host = getattr(request, "param", "http://localhost:8000")
    for key, value in {
        "OIDC_CLIENT_ID": "eg-aa-portal",
        "OIDC_SECRET": "nur-test",
        "OIDC_ISSUER": portal.ISSUER,
        "OIDC_TENANT": "eg-aa",
        "OIDC_SCOPE": "openid profile email role",
        "OIDC_REDIRECT_URI": portal_host + "/callback/",
        "OIDC_POST_LOGOUT_REDIRECT_URI": portal_host + "/",
        "OCTO_TENANT": "eg-aa",
        "DASHBOARD_DEV_MODE": "0",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(portal, "ausstehend", portal.OrderedDict())
    monkeypatch.setattr(portal, "sitzungen", portal.OrderedDict())
    monkeypatch.setattr(portal, "discovery", lambda: {
        "authorization_endpoint": portal.ISSUER + "connect/authorize",
        "token_endpoint": portal.ISSUER + "connect/token",
        "userinfo_endpoint": portal.ISSUER + "connect/userinfo",
        "jwks_uri": portal.ISSUER + "jwks",
        "end_session_endpoint": portal.ISSUER + "connect/endsession",
    })
    monkeypatch.setattr(portal, "oidc_schluesselserver", lambda _: SimpleNamespace(
        get_signing_key=lambda kid: SimpleNamespace(key=schluessel.public_key()),
    ))
    datei = tmp_path / "zuordnung.json"
    datei.write_text(json.dumps({"konto-aa": ["eigener-punkt"]}), encoding="utf-8")
    monkeypatch.setenv("EG_OIDC_MITGLIEDER_DATEI", str(datei))
    monkeypatch.setattr(main, "lade_messdaten_anker", lambda: [
        {"rtId": anker, "obisCode": "G.01", "parent": {"items": [{"rtId": punkt}]}}
        for anker, punkt in [("eigener-anker", "eigener-punkt"), ("fremder-anker", "fremder-punkt")]
    ])
    monkeypatch.setattr(main, "qualitaet_eines_ankers", lambda *_: {"datenqualitaet": {}})
    monkeypatch.setattr(main, "lade_nettoverlauf", lambda *_: {"tage": []})
    client = TestClient(main.app, base_url=portal_host, client=("127.0.0.1", 50000), follow_redirects=False)
    http_client = httpx.Client
    with client:
        def anmelden(aenderungen=None, userinfo=None, state_gueltig=True):
            start = client.get("/auth/login")
            assert start.status_code == 303
            ziel = urlsplit(start.headers["location"])
            params = {name: werte[0] for name, werte in parse_qs(ziel.query).items()}
            assert (ziel.hostname, params["acr_values"], params["redirect_uri"]) == (
                "connect.machasing.com", "tenant:eg-aa", portal_host + "/callback/",
            )
            assert params["code_challenge_method"] == "S256"
            assert "client_secret" not in params
            claims = {
                "iss": portal.ISSUER, "aud": "eg-aa-portal", "tenant_id": "eg-aa",
                "sub": "konto-aa", "name": "FH Testkonto", "role": "EnergyCommunityManagement",
                "iat": int(time.time()) - 1, "exp": int(time.time()) + 600,
                "nonce": params["nonce"], "at_hash": portal.b64sha256("test-access", halblaenge=True),
                **(aenderungen or {}),
            }
            token = jwt.encode(claims, schluessel, algorithm="RS256", headers={"kid": "test-key"})

            def oidc(request):
                if request.url.path == "/connect/userinfo":
                    assert request.headers["Authorization"] == "Bearer test-access"
                    return httpx.Response(200, json=userinfo)
                assert request.url.path == "/connect/token"
                form = {name: werte[0] for name, werte in parse_qs(request.content.decode()).items()}
                assert form["acr_values"] == "tenant:eg-aa"
                assert form["client_secret"] == "nur-test"
                assert form["redirect_uri"] == portal_host + "/callback/"
                assert portal.b64sha256(form["code_verifier"]) == params["code_challenge"]
                return httpx.Response(200, json={
                    "id_token": token, "access_token": "test-access", "token_type": "Bearer",
                })

            with monkeypatch.context() as m:
                m.setattr(portal.httpx, "Client", lambda **args: http_client(
                    transport=httpx.MockTransport(oidc), **args,
                ))
                callback = client.get("/callback/", params={
                    "state": params["state"] if state_gueltig else "unpassend", "code": "test-code",
                })
            return callback, token, params["state"]

        yield client, anmelden


def test_admin_sitzung_logout_und_wiederverwendung(umgebung):
    client, anmelden = umgebung
    assert client.get("/dashboard/api/nettoverlauf?datum=2026-10-24").status_code == 404
    assert client.get("/dashboard/api/demo/rolle").status_code == 404
    callback, token, state = anmelden()
    assert callback.status_code == 303 and callback.headers["location"] == "/dashboard"
    assert "HttpOnly" in callback.headers["set-cookie"]
    assert token not in callback.headers["set-cookie"]
    assert client.get("/auth/session").json()["rolle"] == "admin"
    assert client.get("/dashboard/api/nettoverlauf?datum=2026-10-24").status_code == 200
    assert client.get("/callback/", params={"code": "test-code", "state": state}).status_code == 400
    assert client.post("/auth/logout", headers={"Origin": "https://anders.example"}).status_code == 403
    assert client.get("/auth/session").json()["rolle"] == "admin"
    antwort = client.post("/auth/logout", headers={"Origin": "http://localhost:8000"})
    assert antwort.status_code == 200
    assert 'method="post"' in antwort.text and "id_token_hint" in antwort.text and token in antwort.text
    assert "no-store" in antwort.headers["Cache-Control"]
    assert client.get("/auth/session").json()["rolle"] is None


@pytest.mark.parametrize("umgebung", ["http://localhost:8000", "https://eg-aa-portal.machasing.com"], indirect=True)
def test_logout_waehlt_mandanten_in_der_url_und_kehrt_zum_dashboard_zurueck(umgebung):
    client, anmelden = umgebung
    origin = str(client.base_url).rstrip("/")
    _, token, _ = anmelden()
    antwort = client.post("/auth/logout", headers={"Origin": origin})
    assert antwort.status_code == 200
    assert 'action="https://connect.machasing.com/connect/endsession?acr_values=tenant%3Aeg-aa"' in antwort.text
    assert 'name="client_id" value="eg-aa-portal"' in antwort.text
    assert f'name="id_token_hint" value="{token}"' in antwort.text
    assert f'name="post_logout_redirect_uri" value="{origin}/"' in antwort.text
    assert client.get("/auth/session").json()["rolle"] is None
    assert client.get("/").headers["location"] == "/dashboard"
    assert client.get("/dashboard").status_code == 200


def test_mitglied_aus_userinfo_sieht_nur_eigene_messreihen(umgebung):
    client, anmelden = umgebung
    callback, _, _ = anmelden({"role": None}, {
        "sub": "konto-aa", "role": ["EnergyCommunityReporting"],
    })
    assert callback.status_code == 303
    assert client.get("/auth/session").json()["rolle"] == "mitglied"
    assert client.get("/dashboard/api/nettoverlauf?datum=2026-10-24").status_code == 403
    assert client.get("/dashboard/api/messreihen").json() == {
        "messreihen": [{"anker_id": "eigener-anker", "obis_code": "G.01"}],
    }
    for anker, status in [("eigener-anker", 200), ("fremder-anker", 403)]:
        antwort = client.post("/eg/benutzer/datenqualitaet", json={"anker_id": anker, "datum": "2026-10-24"})
        assert antwort.status_code == status


@pytest.mark.parametrize(("claims", "status"), [
    ({"nonce": "falsch"}, 401),
    ({"aud": "anderer-client"}, 401),
    ({"tenant_id": "anderer-mandant"}, 403),
    ({"role": "UserManagement"}, 403),
    ({"exp": 1}, 401),
    ({"nbf": 4102444800}, 401),
    ({"at_hash": "passt-nicht"}, 401),
])
def test_unzulaessige_identitaet(umgebung, claims, status):
    client, anmelden = umgebung
    assert anmelden(claims)[0].status_code == status
    assert client.get("/auth/session").json()["rolle"] is None


def test_state_und_userinfo_subject(umgebung):
    client, anmelden = umgebung
    assert anmelden(state_gueltig=False)[0].status_code == 400
    assert anmelden({"role": None}, {
        "sub": "anderes-konto", "role": "EnergyCommunityManagement",
    })[0].status_code == 401
    assert client.get("/auth/session").json()["rolle"] is None


def test_portal_https_cookie_und_exakte_callback_uri(umgebung, monkeypatch):
    host = "https://eg-aa-portal.machasing.com"
    monkeypatch.setenv("OIDC_REDIRECT_URI", host + "/callback/")
    monkeypatch.setenv("OIDC_POST_LOGOUT_REDIRECT_URI", host + "/")
    with TestClient(main.app, base_url=host, follow_redirects=False) as client:
        start = client.get("/auth/login")
        assert start.status_code == 303
        cookie = start.headers["set-cookie"]
        assert cookie.startswith("__Host-eg_aa_login=")
        assert all(wert in cookie for wert in ("Secure", "HttpOnly", "SameSite=lax", "Path=/"))
        cfg = parse_qs(urlsplit(start.headers["location"]).query)
        assert cfg["redirect_uri"] == [host + "/callback/"]
        monkeypatch.setenv("OIDC_REDIRECT_URI", host + "/callback")
        assert client.get("/auth/login").status_code == 503


def test_mit_portal_admin_bleibt_lokaler_testmarkt_bedienbar(umgebung, monkeypatch):
    client, anmelden = umgebung
    monkeypatch.setenv("EG_PARTNER_TEST", "1")
    monkeypatch.setattr(main, "dashboard_loopback", lambda _: True)
    monkeypatch.setattr(main, "schliesse_lokalen_testmarkt", lambda _: None)
    assert anmelden()[0].status_code == 303
    pfad = "/dashboard/api/testmarkt/abschluss?datum=2026-10-24"
    assert client.post(pfad).status_code == 403
    assert client.post(pfad, headers={"X-EG-AA-Action": "1"}).status_code == 204
    monkeypatch.setenv("EG_PARTNER_TEST", "0")
    assert client.post(pfad, headers={"X-EG-AA-Action": "1"}).status_code == 403


def test_callback_query_wird_nicht_protokolliert():
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, "%s %s %s %s %s",
        ("test-client", "GET", "/callback/?code=test-code&state=test-state", "1.1", 303), None,
    )
    assert portal.CallbackOhneParameter().filter(record)
    assert record.args[2] == "/callback/"


@pytest.mark.parametrize("umgebung", ["https://eg-aa-portal.machasing.com"], indirect=True)
def test_erneute_anmeldung_ersetzt_https_sitzung(umgebung):
    client, anmelden = umgebung
    name = "__Host-eg_aa_portal"
    erste = anmelden()[0]
    assert erste.status_code == 303
    alt = client.cookies.get(name)
    assert 0 < client.get("/auth/session").json()["rest_ms"] <= 3600000
    zweite = anmelden()[0]
    assert zweite.status_code == 303
    neu = client.cookies.get(name)
    assert neu and alt and neu != alt
    assert alt not in portal.sitzungen and neu in portal.sitzungen
    for antwort in (erste, zweite):
        for cookie in antwort.headers.get_list("set-cookie"):
            assert cookie.startswith("__Host-") and "Domain=" not in cookie
            assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=lax", "Path=/"))
    client.cookies.clear()
    client.cookies.set(name, alt)
    assert client.get("/auth/session").json()["rest_ms"] == 0
    assert client.get("/dashboard/api/nettoverlauf?datum=2026-10-24").status_code == 404


def test_mitglied_ohne_zugriff_auf_verwaltungsfunktionen(umgebung):
    client, anmelden = umgebung
    assert anmelden({"role": "EnergyCommunityReporting"})[0].status_code == 303
    tag = "2026-10-24"
    basis = "/dashboard/api/"
    for pfad in ("importstatus", "importlaeufe", "monatsprofil", "tagesprofil", "nettoverlauf",
                 "grundabrechnung", "uebersicht", "prognose", "datenqualitaet/zeitraum"):
        antwort = client.get(basis + pfad, params={"datum": tag, "von": tag, "bis": tag})
        assert antwort.status_code == 403, pfad
    for pfad in ("tagesprofil", "prognose", "testmarkt", "testmarkt/abschluss"):
        antwort = client.post(basis + pfad, params={"datum": tag}, headers={"X-EG-AA-Action": "1"})
        assert antwort.status_code == 403, pfad
    antwort = client.post(basis + "grundabrechnung/kundenverlauf", json={"datum": tag, "kundennummer": "101"})
    assert antwort.status_code == 403

"""Lokale HTTP-Verträge ohne FH-Zugriff oder echte Identitäten."""
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

import main
from octomesh_oauth import dienst_url


@pytest.mark.parametrize("pfad,status,typ", [
    ("/dashboard", 200, "text/html"),
    ("/healthz", 200, "application/json"),
    ("/auth/session", 200, "application/json"),
    ("/unbekannt", 404, "application/json"),
    ("/datenqualitaet/test", 422, "application/json"),
])
def test_browserantwort(pfad, status, typ):
    with TestClient(main.app, base_url="http://localhost:8000") as client:
        antwort = client.get(pfad)
    assert antwort.status_code == status
    assert antwort.headers["content-type"].split(";")[0] == typ
    assert antwort.headers["cache-control"] == "no-store"
    assert antwort.headers["referrer-policy"] == "no-referrer"
    assert antwort.headers["x-content-type-options"] == "nosniff"
    csp = antwort.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in csp
    if typ == "application/json":
        assert "sandbox" in csp
        assert antwort.json()
    else:
        assert "charset=utf-8" in antwort.headers["content-type"]


def test_betriebsantworten_ohne_interne_details(monkeypatch):
    for feld in ("TENANT", "CLIENT_ID", "CLIENT_SECRET", "API_KEY"):
        monkeypatch.setattr(main, feld, "test")
    with TestClient(main.app) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        monkeypatch.setattr(main, "token", lambda: "test")
        assert client.get("/readyz").json() == {"status": "bereit"}

        def ausfall():
            raise RuntimeError("interner Fehlertext")

        monkeypatch.setattr(main, "token", ausfall)
        antwort = client.get("/readyz")
        assert antwort.status_code == 503 and "interner Fehlertext" not in antwort.text


def test_passwortfelder():
    felder = {}

    class Formular(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag == "input":
                feld = dict(attrs)
                felder[feld.get("id")] = feld

    with TestClient(main.app) as client:
        Formular().feed(client.get("/dashboard").text)
    for name in ("kunden-passwort", "pw-aktuell", "pw-neu", "pw-wiederholen"):
        feld = felder[name]
        assert feld["type"] == "password" and "onpaste" not in feld
        assert feld["autocomplete"] == (
            "new-password" if name in ("pw-neu", "pw-wiederholen") else "current-password"
        )


@pytest.mark.parametrize("adresse", [
    "http://extern.example", "https://user@extern.example", "https://", "https://extern.example/?a=b",
])
def test_octomesh_ziel(adresse):
    with pytest.raises(ValueError):
        dienst_url(adresse)
    assert dienst_url("https://assets.machasing.com") == "https://assets.machasing.com"
    assert dienst_url("http://127.0.0.1:8000") == "http://127.0.0.1:8000"


def test_stream_bleibt_ndjson(monkeypatch):
    monkeypatch.setattr(main, "pruefe_dashboard_zugriff", lambda *_: None)
    monkeypatch.setattr(main, "datenqualitaet_zeitraum_stream", lambda *_: iter(['{"ok":true}\n']))
    with TestClient(main.app) as client:
        antwort = client.get("/dashboard/api/datenqualitaet/zeitraum?von=2026-10-24&bis=2026-10-24")
    assert antwort.status_code == 200 and antwort.json() == {"ok": True}
    assert antwort.headers["content-type"] == "application/x-ndjson"
    assert antwort.headers["x-accel-buffering"] == "no"
    assert "sandbox" in antwort.headers["content-security-policy"]

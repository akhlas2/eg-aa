"""Admin-OIDC und Konten prüfen. PostgreSQL-Test nur mit temporärer Tabelle."""
import os
from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import kunden_lokal as kunden
import kundenverwaltung as verwaltung
import main
import portal_oidc as portal
from test_portal_oidc import schluessel, umgebung  # gemeinsame signierte OIDC-Testanmeldung

PFAD = "/dashboard/api/kundenkonten"
HOST = "http://localhost:8000"
HEADER = {"Origin": HOST, "X-EG-AA-Action": "1"}
AUFTRAG = {"nummer": "101", "aktion": "anlegen"}


@pytest.fixture
def lokal(umgebung, monkeypatch):
    monkeypatch.setenv("EG_KUNDENLOGIN", "1")
    monkeypatch.setenv("EG_POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("EG_POSTGRES_PORT", "55432")
    monkeypatch.setattr(verwaltung, "TENANT", "eg-aa")
    monkeypatch.setattr(kunden, "TENANT", "eg-aa")
    monkeypatch.setattr(verwaltung, "kundenverzeichnis", lambda: {"101": ("a", "Test A"), "102": ("b", "Test B")})
    return umgebung


def test_nur_admin(lokal):
    client, anmelden = lokal
    for _ in range(2):
        assert client.get(PFAD).status_code == 403
        assert client.post(PFAD, headers=HEADER, json=AUFTRAG).status_code == 403
        anmelden({"role": "EnergyCommunityReporting"})


def test_admin_ursprung_und_lokale_grenzen(lokal, monkeypatch):
    client, anmelden = lokal
    assert anmelden()[0].status_code == 303
    for header in ({"Origin": HOST}, {**HEADER, "Origin": "https://example.org"}):
        assert client.post(PFAD, headers=header, json=AUFTRAG).status_code == 403
    assert client.post(PFAD, headers=HEADER, json={**AUFTRAG, "nummer": "999"}).status_code == 404
    assert client.post(PFAD, headers=HEADER, json={**AUFTRAG, "rolle": "admin"}).status_code == 422
    assert client.post(PFAD, headers=HEADER, json={**AUFTRAG, "aktion": "loeschen"}).status_code == 422
    monkeypatch.setenv("EG_KUNDENLOGIN", "0")
    assert client.get(PFAD).status_code == 404
    assert client.post(PFAD, headers=HEADER, json=AUFTRAG).status_code == 404


def test_mehrdeutige_kundennummer(monkeypatch):
    eintrag = {"customerNumber": "101", "rtId": "a", "contact": {}}
    daten = {"runtime": {"energyCommunityCustomer": {
        "items": [eintrag, dict(eintrag, rtId="b")], "totalCount": 2, "pageInfo": {"hasNextPage": False}}}}
    monkeypatch.setattr(verwaltung, "token", lambda: "test")
    monkeypatch.setattr(verwaltung, "octomesh_abfrage", Mock(return_value=daten))
    with pytest.raises(portal.HTTPException) as fehler:
        verwaltung.kundenverzeichnis()
    assert fehler.value.status_code == 502


@pytest.mark.skipif(os.getenv("EG_KONTEN_DB_TEST") != "1", reason="Lokales PostgreSQL explizit aktivieren")
@pytest.mark.parametrize("umgebung", [HOST, "https://eg-aa-portal.machasing.com"], indirect=True)
def test_kontenlebenszyklus_mit_temporaerer_tabelle(lokal, monkeypatch):

    admin, anmelden = lokal
    host = str(admin.base_url).rstrip("/")
    header = {**HEADER, "Origin": host}
    assert anmelden()[0].status_code == 303
    kunden.kontoschema.cache_clear()
    kunden.versuche.clear()
    with kunden.verbinde_tagessummen() as db:
        db.execute("""CREATE TEMP TABLE lokale_kundenkonten (
            mandant text, kundennummer text, kunde_id text UNIQUE, salz bytea, passworthash bytea,
            PRIMARY KEY (mandant, kundennummer))""")
        db.execute("SET LOCAL search_path TO pg_temp")
        assert db.execute("SELECT to_regclass('lokale_kundenkonten') = to_regclass('pg_temp.lokale_kundenkonten')").fetchone()[0]

        @contextmanager
        def test_db():
            with db.transaction():
                yield db

        monkeypatch.setattr(verwaltung, "verbinde_tagessummen", test_db)
        monkeypatch.setattr(kunden, "verbinde_tagessummen", test_db)

        # Alle Verbindungen verwenden weiterhin ausschließlich die lokale temporäre Tabelle.
        if host.startswith("https://"):
            monkeypatch.setenv("EG_POSTGRES_HOST", "eg-aa-postgres")
            monkeypatch.setenv("EG_POSTGRES_PORT", "5432")
            monkeypatch.setenv("EG_PARTNER_TEST", "0")
            monkeypatch.setenv("EG_KUNDENLOGIN", "fh")

        def aktion(name, nr="101", status=200):
            antwort = admin.post(PFAD, headers=header, json={"aktion": name, "nummer": nr})
            assert antwort.status_code == status
            assert antwort.headers["cache-control"] == "no-store"
            return antwort.json().get("passwort")

        def login(client, nr, pw):
            return client.post("/auth/kunde", headers=header, json={"nummer": nr, "passwort": pw}).status_code

        def aktiv(client):
            return client.get("/auth/session").json()["kundenkonto"]

        def browser(port):
            return TestClient(main.app, base_url=host, client=("127.0.0.1", port))

        def frist():
            return db.execute("""SELECT start_gueltig_bis BETWEEN
                statement_timestamp() + interval '5 months' - interval '1 minute'
                AND statement_timestamp() + interval '5 months'
                FROM lokale_kundenkonten WHERE kundennummer = '101'""").fetchone()[0]

        try:
            # Vor der Migration enthält die temporäre Tabelle keine Fristspalte.
            db.execute("""INSERT INTO lokale_kundenkonten VALUES
                ('eg-aa', '999', 'bestand', %s, %s)""", (bytes(16), bytes(64)))
            assert admin.get(PFAD).json()["kunden"][0]["status"] == "fehlt"
            assert db.execute("""SELECT start_gueltig_bis FROM lokale_kundenkonten
                WHERE kundennummer = '999'""").fetchone() == (None,)
            alt = aktion("anlegen")
            assert frist()
            anderes = aktion("anlegen", "102")
            assert alt and anderes and alt != anderes
            aktion("anlegen", status=409)
            liste = admin.get(PFAD)
            assert liste.headers["cache-control"] == "no-store"
            assert set(liste.json()["kunden"][0]) == {"nummer", "name", "status"}
            assert alt not in liste.text and anderes not in liste.text
            with browser(10001) as a, browser(10002) as b:
                assert login(a, "101", alt) == login(b, "102", anderes) == 200
                if host.startswith("https://"):
                    assert a.cookies.get("__Host-eg_aa_portal")
                    assert not a.cookies.get("eg_aa_portal")
                    assert admin.post(PFAD, headers=HEADER, json=AUFTRAG).status_code == 403
                assert a.get(PFAD).status_code == 403
                assert a.post(PFAD, headers=header, json=AUFTRAG).status_code == 403
                tag = "/dashboard/api/mein-tag?datum=2026-12-10"
                pfad = "/auth/kunde/passwort"
                monkeypatch.setattr(kunden, "token", lambda: "test")
                monkeypatch.setattr(kunden, "eigener_tag", lambda datum, konto, abfrage: {"nr": konto[0]})
                assert a.get(tag).json() == {"nr": "101"}
                wert = "Testphrase freiwilliger Wechsel"
                daten = {"bisher": alt, "neu": wert, "bestaetigung": wert}
                haeufig = "123456789012345"
                abgelehnt = a.post(pfad, headers=header, json={
                    **daten, "neu": haeufig, "bestaetigung": haeufig,
                })
                assert abgelehnt.status_code == 400 and "häufig" in abgelehnt.text
                assert haeufig not in abgelehnt.text and frist()
                assert a.post(pfad, json=daten).status_code == 403
                assert admin.post(pfad, headers=header, json=daten).status_code == 403
                for falsch, status in [
                    ({"neu": "kurz"}, 400), ({"neu": alt, "bestaetigung": alt}, 400),
                    ({"bestaetigung": "andere Testphrase"}, 400),
                    ({"nummer": "102"}, 400), ({"bisher": anderes}, 401),
                ]:
                    antwort = a.post(pfad, headers=header, json={**daten, **falsch})
                    assert antwort.status_code == status
                    assert alt not in antwort.text and wert not in antwort.text
                assert a.get(tag).json() == {"nr": "101"}
                with browser(10003) as parallel:
                    assert login(parallel, "101", alt) == 200
                    key = a.cookies.get(portal.einstellungen().cookie("portal"))
                    ok = a.post(pfad, headers=header, json=daten)
                    assert ok.status_code == 200 and ok.headers["cache-control"] == "no-store"
                    assert frist() is None
                    assert wert not in ok.text and a.cookies.get(portal.einstellungen().cookie("portal")) != key
                    assert not aktiv(parallel) and aktiv(b)
                    assert a.get(tag).json() == {"nr": "101"}
                    assert login(parallel, "101", alt) == 401
                    assert login(parallel, "101", wert) == 200
                    assert parallel.get(tag).json() == {"nr": "101"}
                    alt = "Frei gewählte längere Testphrase"
                    assert a.post(pfad, headers=header, json={
                        "bisher": wert, "neu": alt, "bestaetigung": alt,
                    }).status_code == 200
                    assert not aktiv(parallel) and aktiv(a) and aktiv(b)
                    assert login(parallel, "101", wert) == 401
                aktion("sperren")
                assert not aktiv(a) and aktiv(b)
                assert login(a, "101", alt) == 401
                aktion("freigeben")
                assert login(a, "101", alt) == 200
                neu = aktion("passwort")
                assert frist()
                assert neu and neu != alt and not aktiv(a) and aktiv(b)
                assert login(a, "101", alt) == 401
                assert login(a, "101", neu) == 200
                assert a.get(tag).json() == {"nr": "101"}
                aktion("sperren")
                neu = aktion("passwort")
                assert login(a, "101", neu) == 401
                aktion("freigeben")
                assert login(a, "101", neu) == 200 and aktiv(b)
                db.execute("""UPDATE lokale_kundenkonten SET start_gueltig_bis = statement_timestamp()
                              WHERE kundennummer = '101'""")
                assert admin.get(PFAD).json()["kunden"][0]["status"] == "abgelaufen"
                assert a.post(pfad, headers=header, json={**daten, "bisher": neu}).status_code == 401
                with browser(10004) as frisch:
                    assert login(frisch, "101", neu) == 401
                    ersatz = aktion("passwort")
                    assert frist() and login(frisch, "101", ersatz) == 200
                    assert not aktiv(a) and aktiv(b)
                monkeypatch.setattr(verwaltung, "kundenverzeichnis", lambda: {"101": ("fremd", "Geändert")})
                aktion("passwort", status=409)
        finally:
            kunden.kontoschema.cache_clear()
            kunden.versuche.clear()
            db.rollback()

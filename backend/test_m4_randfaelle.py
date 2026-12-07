"""Reproduzierbare M4-Randfälle mit simulierten OctoMesh-Messwerten."""

import datetime as dt
import os
from contextlib import nullcontext
from decimal import Decimal
from uuid import uuid4

import pytest
from psycopg import sql

import import_tagessummen as importer
import tagessummen_db
import viertelstunden_db
from grundabrechnung import (
    ANGEBOT,
    GESAMTVERBRAUCH,
    UEBERSCHUSS,
    VERBRAUCH,
    abrechnungszeile,
    berechne_euro_vorschau,
    summiere_intervalle,
)
from tagessummen_db import GESAMTERZEUGUNG
from tagesbilanz import pruefe_verteilung

TAG = dt.date(2024, 1, 15)
MANDANT = "eg-test-m4"


def test_tag_ohne_erzeugung_hat_bedarf_und_keine_ueberschussquote():
    summen = {
        GESAMTVERBRAUCH: Decimal("96"),
        GESAMTERZEUGUNG: Decimal("0"),
        VERBRAUCH: Decimal("0"),
        ANGEBOT: Decimal("0"),
        UEBERSCHUSS: Decimal("0"),
    }
    zeilen = [(TAG, register, kwh, 0, True) for register, kwh in summen.items()]
    (tag,) = tagessummen_db.nettoverlauf_aus_registern(MANDANT, TAG, zeilen, 1)["tage"]
    assert tag == {
        "datum": TAG.isoformat(), "status": "vollstaendig", "position": "DEMAND", "netto_kwh": -96.0,
    }
    (monat,) = tagessummen_db.monatsprofil_aus_registern(zeilen)
    assert monat["erzeugung_kwh"] == 0
    assert monat["deckungsgrad_prozent"] == 0
    assert monat["ueberschussquote_prozent"] is None

    register = {code: {"kwh": menge, "anzahl_werte": 96} for code, menge in summen.items()}
    assert pruefe_verteilung(register)["status"] == "stimmig"
    del register[UEBERSCHUSS]
    assert pruefe_verteilung(register)["status"] == "nicht_pruefbar"
    ohne_ueberschussregister = [zeile for zeile in zeilen if zeile[1] != UEBERSCHUSS]
    (tag,) = tagessummen_db.nettoverlauf_aus_registern(MANDANT, TAG, ohne_ueberschussregister, 1)["tage"]
    assert tag["status"] == "unvollstaendig" and tag["netto_kwh"] is None


@pytest.fixture
def isoliertes_postgres(monkeypatch):
    if os.getenv("EG_M4_POSTGRES_TEST") != "1":
        pytest.skip("Für den Nachmeldetest das lokale PostgreSQL mit EG_M4_POSTGRES_TEST=1 verwenden")

    monkeypatch.setenv("EG_POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("EG_POSTGRES_PORT", "55432")
    schema = sql.Identifier(f"m4_test_{uuid4().hex}")
    with tagessummen_db.verbinde_tagessummen() as db, db.transaction(force_rollback=True):
        db.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        db.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
        for modul in (importer, tagessummen_db, viertelstunden_db):
            monkeypatch.setattr(modul, "verbinde_tagessummen", lambda: nullcontext(db))
        monkeypatch.setattr(importer, "TENANT", MANDANT)
        yield db


def test_nachmeldung_schliesst_luecke_und_korrektur_bleibt_versioniert(isoliertes_postgres, monkeypatch):
    _, _, intervalle = importer.tagesintervalle(TAG)
    erstes_ende = min(intervalle)
    reihen = [
        (punkt, register, f"test-{index}", dict.fromkeys(intervalle, (Decimal(kwh), "L1")))
        for index, (punkt, register, kwh) in enumerate((
            ("verbraucher", GESAMTVERBRAUCH, "1"),
            ("erzeuger", GESAMTERZEUGUNG, "0.25"),
            ("verbraucher", VERBRAUCH, "0.25"),
            ("erzeuger", ANGEBOT, "0.25"),
            ("erzeuger", UEBERSCHUSS, "0"),
        ))
    ]
    verbrauch = reihen[0][3]
    del verbrauch[erstes_ende]
    monkeypatch.setattr(importer, "lade_messreihen", lambda *_: iter(reihen))

    def tagessummen(datum):
        zeilen = []
        for punkt, register, anker, werte in reihen:
            mengen = importer.summiere_intervalle(intervalle, [werte])
            zeilen.append((
                importer.TENANT, datum, punkt, register, anker,
                sum(wert for wert, _ in werte.values()) if werte else None,
                mengen["kwh"], len(werte), mengen["fehlend"], mengen["ausgeschlossen"],
            ))
        return zeilen

    monkeypatch.setattr(importer, "lade_tag", tagessummen)

    importer.importiere_zeitraum(TAG, TAG)
    (tag,) = tagessummen_db.lade_nettoverlauf(MANDANT, TAG, 1)["tage"]
    assert tag["status"] == "unvollstaendig" and tag["netto_kwh"] is None

    verbrauch[erstes_ende] = (Decimal("1"), "L1")
    importer.importiere_zeitraum(TAG, TAG)
    importer.importiere_viertelstunden(TAG)
    (tag,) = tagessummen_db.lade_nettoverlauf(MANDANT, TAG, 1)["tage"]
    assert tag["status"] == "vollstaendig" and tag["netto_kwh"] == -72.0

    verbrauch[erstes_ende] = (Decimal("1.5"), "L2")
    importer.importiere_zeitraum(TAG, TAG)
    importer.importiere_viertelstunden(TAG)
    importer.importiere_viertelstunden(TAG)

    db = isoliertes_postgres
    revisionen = db.execute(
        """
        SELECT revision, kwh, qualitaet FROM viertelstunden
        WHERE mandant = %s AND liefertag = %s AND register = %s AND intervall_ende = %s
        ORDER BY revision
        """,
        (MANDANT, TAG, GESAMTVERBRAUCH, erstes_ende),
    ).fetchall()
    assert revisionen == [(1, Decimal("1"), "L1"), (2, Decimal("1.5"), "L2")]
    assert db.execute("SELECT count(*) FROM viertelstunden").fetchone()[0] == 481
    profil = viertelstunden_db.lade_tagesprofil(MANDANT, TAG)
    assert len(profil["intervalle"]) == 96
    assert profil["intervalle"][0]["verbrauch_kwh"] == 1.5
    (tag,) = tagessummen_db.lade_nettoverlauf(MANDANT, TAG, 1)["tage"]
    assert tag["netto_kwh"] == -72.5


def test_l3_bleibt_aus_energiemengen_und_euro_vorschau_ausgeschlossen():
    _, _, intervalle = importer.tagesintervalle(TAG)
    zeiten = sorted(intervalle)[:3]
    verbrauch = dict(zip(zeiten, [(Decimal("1.5"), "L1"), (Decimal("0.5"), "L2"), (Decimal("100"), "L3")]))
    angeboten = dict.fromkeys(zeiten, (Decimal("2"), "L1"))
    ueberschuss = dict(zip(zeiten, [(Decimal("0.5"), "L2"), (Decimal("0.5"), "L1"), (Decimal("0.5"), "L3")]))
    kunde = abrechnungszeile({
        "verbrauch": [summiere_intervalle(zeiten, [verbrauch])],
        "erzeugung": [summiere_intervalle(zeiten, [angeboten, ueberschuss])],
    })
    vorschau = berechne_euro_vorschau([kunde], [
        {"rtWellKnownName": "demo-energy-price-consumption", "currency": "EUR", "price": Decimal("0.18")},
        {"rtWellKnownName": "demo-energy-price-feed-in", "currency": "EUR", "price": Decimal("0.10")},
    ])
    assert kunde == {
        "verbrauch_kwh": Decimal("2"), "erzeugung_kwh": Decimal("3"),
        "beruecksichtigt": 4, "fehlend": 0, "ausgeschlossen": 2,
        "verbrauch_eur": Decimal("0.36"), "erzeugung_eur": Decimal("0.30"),
    }
    assert vorschau["summen_eur"] == {"verbrauch": Decimal("0.36"), "erzeugung": Decimal("0.30")}

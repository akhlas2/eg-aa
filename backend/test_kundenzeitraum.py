import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

import pytest

import kundenzeitraum as k
from data_quality import ZEITZONE

TAG = dt.date(2026, 12, 10)
JETZT = dt.datetime(2026, 12, 13, 11, tzinfo=ZEITZONE)


def liste(*items):
    return {"items": list(items), "totalCount": len(items), "pageInfo": {"hasNextPage": False}}


def daten():
    def punkt(n, haus):
        return {"rtId": n, "parent": liste({"rtId": haus}), "state": "ACTIVE",
                "periods": liste({"timeRange": {"from": "2026-12-10T00:00:00+01:00",
                                                "to": "2027-01-01T00:00:00+01:00"}})}
    return {
        "energyCommunityConsumer": liste(punkt("v", "haus"), punkt("f", "fremd")),
        "energyCommunityProducer": liste(punkt("e", "haus")),
        "basicEnergyEnergyMeasurement": liste(*[
            {"rtId": n + code, "parent": liste({"rtId": n}), "obisCode": code}
            for n, codes in (("v", (k.GESAMTVERBRAUCH, k.VERBRAUCH)),
                             ("e", (k.GESAMTERZEUGUNG, k.ANGEBOT, k.UEBERSCHUSS)))
            for code in codes]),
        "energyCommunityEnergyPrice": liste(
            {"rtWellKnownName": "demo-energy-price-consumption", "currency": "EUR", "price": "0.18"},
            {"rtWellKnownName": "demo-energy-price-feed-in", "currency": "EUR", "price": "0.10"}),
    }


def register():
    return {(tag, n, code, n + code, 96): Decimal(menge)
            for tag in (TAG, TAG + dt.timedelta(days=1))
            for n, code, menge in (("v", k.GESAMTVERBRAUCH, "2"), ("v", k.VERBRAUCH, "1.03"),
                                   ("e", k.GESAMTERZEUGUNG, "4"), ("e", k.ANGEBOT, "3"),
                                   ("e", k.UEBERSCHUSS, "0.25"))}


def test_monat_und_jahr_nur_eigene_teilnahme_mit_tagesrundung(monkeypatch):
    lesen = Mock(return_value=register())
    monkeypatch.setattr(k, "lade_eigene_register", lesen)
    monat, jahr = [k.eigener_zeitraum(TAG, art, "eg-aa", daten(), {"haus"}, JETZT)
                   for art in ("monat", "jahr")]
    for aufruf in lesen.call_args_list:
        assert set(aufruf.args[1]) == {"v", "e"}
    assert monat["laufend"] and monat["bis"] == dt.date(2026, 12, 11)
    assert len(monat["zeilen"]) == 11 and len(jahr["zeilen"]) == 12
    assert monat["zeilen"][8]["teilnahmetage"] == 0
    assert monat["zeilen"][8]["saldo_eur"] is None
    for z in [monat, jahr, jahr["zeilen"][-1]]:
        assert z["teilnahmetage"] == 2 and z["lueckentage"] == 0
        assert z["gesamtverbrauch_kwh"] == 4 and z["gesamterzeugung_kwh"] == 8
        assert z["verbrauch_kwh"] == Decimal("2.06") and z["erzeugung_kwh"] == Decimal("5.50")
        assert z["verbrauch_eur"] == Decimal("0.38") and z["erzeugung_eur"] == Decimal("0.56")
        assert z["saldo_eur"] == Decimal("-0.18")


@pytest.mark.parametrize("grund", ["fehlt", "falscher_anker", "intervallzahl", "negativ"])
def test_keine_teilbetraege_bei_luecken(monkeypatch, grund):
    werte = register()
    key = (TAG, "e", k.UEBERSCHUSS, "e" + k.UEBERSCHUSS, 96)
    del werte[key]
    if grund == "falscher_anker":
        werte[(*key[:3], "fremd", 96)] = Decimal(1)
    if grund == "intervallzahl":
        werte[(*key[:4], 95)] = Decimal(1)
    if grund == "negativ":
        werte[key] = Decimal(5)
    monkeypatch.setattr(k, "lade_eigene_register", Mock(return_value=werte))
    z = k.eigener_zeitraum(TAG, "monat", "eg-aa", daten(), {"haus"}, JETZT)
    assert z["lueckentage"] == 1
    assert z["erzeugung_eur"] is z["saldo_eur"] is z["erzeugung_kwh"] is None
    assert z["verbrauch_eur"] == Decimal("0.38")
    assert z["zeilen"][-1]["erzeugung_eur"] == Decimal("0.28")


def test_schaltmonat_ohne_teilnahme_und_neuer_monat_vor_import(monkeypatch):
    lesen = Mock(return_value={})
    monkeypatch.setattr(k, "lade_eigene_register", lesen)
    z = k.eigener_zeitraum(dt.date(2024, 2, 1), "monat", "eg-aa", daten(), {"haus"}, JETZT)
    assert len(z["zeilen"]) == 29 and not z["laufend"] and z["saldo_eur"] is None
    lesen.reset_mock()
    z = k.eigener_zeitraum(TAG, "monat", "eg-aa", daten(), {"haus"}, JETZT.replace(day=1))
    assert z["bis"] is None and not z["zeilen"] and z["saldo_eur"] is None
    lesen.assert_not_called()


def test_nur_bezug_nullverbrauch_und_fehlender_tarif(monkeypatch):
    stamm = daten()
    stamm["energyCommunityProducer"] = liste()
    werte = {key: Decimal(0) for key in register()}
    monkeypatch.setattr(k, "lade_eigene_register", Mock(return_value=werte))
    z = k.eigener_zeitraum(TAG, "monat", "eg-aa", stamm, {"haus"}, JETZT)
    assert z["saldo_eur"] == 0 and z["erzeugung_eur"] is None
    stamm["energyCommunityEnergyPrice"] = liste()
    z = k.eigener_zeitraum(TAG, "monat", "eg-aa", stamm, {"haus"}, JETZT)
    assert z["verbrauch_kwh"] == 0 and z["saldo_eur"] is None

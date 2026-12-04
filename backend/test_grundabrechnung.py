import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

from fastapi.testclient import TestClient

import main
import grundabrechnung
from grundabrechnung import berechne_euro_vorschau, summiere_intervalle
from permissions import Benutzer, Rolle


URL = "/dashboard/api/grundabrechnung?datum=2026-10-24"


def test_anlage_ohne_kundenzuordnung_blockiert_abrechnung_nicht(monkeypatch):
    def liste(*items):
        return {"items": list(items), "totalCount": len(items), "pageInfo": {"hasNextPage": False}}

    def punkt(kennung, anlage):
        return {"rtId": kennung, "name": kennung, "state": "ACTIVE", "periods": liste(),
                "parent": liste({"rtId": anlage})}

    def anker(kennung, zaehlpunkt):
        return {"rtId": kennung, "obisCode": grundabrechnung.VERBRAUCH, "parent": liste({"rtId": zaehlpunkt})}

    daten = {
        "energyCommunityCustomer": liste({
            "rtId": "kunde", "customerNumber": "100", "facilities": liste({"rtId": "anlage-kunde"}),
        }),
        "energyCommunityConsumer": liste(punkt("verbrauch", "anlage-kunde"), punkt("offen", "anlage-ohne-kunde")),
        "energyCommunityProducer": liste(punkt("erzeuger", "anlage-ohne-kunde")),
        "energyCommunityEnergyPrice": liste(),
        "basicEnergyEnergyMeasurement": liste(anker("messreihe", "verbrauch"), anker("offene-reihe", "offen")),
    }
    monkeypatch.setattr(grundabrechnung, "octomesh_abfrage", Mock(return_value={"runtime": daten}))
    zeit = dt.datetime(2026, 10, 24, 8, 15, tzinfo=dt.timezone.utc)
    messwerte = Mock(return_value={zeit: (Decimal("2.5"), "L1")})
    monkeypatch.setattr(grundabrechnung, "lade_messreihe", messwerte)

    abrechnung = grundabrechnung.lade_grundabrechnung(dt.date(2026, 10, 24), "https://beispiel.test", "lokal", "archiv")

    (kunde,) = abrechnung["kunden"]
    assert kunde["kundennummer"] == "100"
    assert kunde["verbrauch_kwh"] == Decimal("2.5")
    assert abrechnung["zuordnungshinweis"] == {
        "zaehlpunkte_ohne_kunde": 2, "davon_mit_abrechnungsregister": 1,
    }
    messwerte.assert_called_once()
    assert messwerte.call_args.args[2] == "messreihe"


def test_teilnahme_beruecksichtigt_historie_und_intervallstart():
    von = dt.datetime(2026, 10, 25, 10, tzinfo=dt.timezone.utc)
    schritt = dt.timedelta(minutes=15)
    zeiten = {von + schritt * i for i in range(-1, 4)}
    zeitraum = {"timeRange": {"from": von.isoformat(), "to": (von + 2 * schritt).isoformat()}}
    punkt = {"state": "INACTIVE", "periods": {
        "items": [zeitraum], "totalCount": 1, "pageInfo": {"hasNextPage": False},
    }}
    assert grundabrechnung.teilnahmeintervalle(punkt, zeiten, schritt) == {von + schritt, von + 2 * schritt}


def test_erzeugungsregister_werden_je_intervall_gepaart():
    zeiten = [dt.datetime(2026, 10, 24, 8, i, tzinfo=dt.timezone.utc) for i in (0, 15, 30, 45)]
    angebot = dict(zip(zeiten, [(Decimal("2.3"), "L1")] * 4))
    ueberschuss = {
        zeiten[0]: (Decimal("0.5"), "L2"),
        zeiten[1]: (Decimal("0.5"), "L3"),
        zeiten[3]: (Decimal("0.5"), "L1"),
    }
    assert summiere_intervalle(zeiten, [angebot, ueberschuss]) == {
        "kwh": Decimal("3.6"),
        "beruecksichtigt": 2,
        "fehlend": 1,
        "ausgeschlossen": 1,
    }


def test_fehlende_werte_ergeben_keine_nullmenge():
    zeiten = [dt.datetime(2026, 10, 24, 8, tzinfo=dt.timezone.utc)]
    ergebnis = summiere_intervalle(zeiten, [{}])
    assert ergebnis["kwh"] is None
    assert ergebnis["fehlend"] == 1


def test_euro_vorschau_addiert_die_gerundeten_kundenbetraege():
    kunden = [
        {"verbrauch_kwh": Decimal("0.25"), "erzeugung_kwh": None},
        {"verbrauch_kwh": Decimal("0.25"), "erzeugung_kwh": Decimal("1.234")},
    ]
    preise = [
        {"rtWellKnownName": "demo-energy-price-consumption", "price": Decimal("0.18"), "currency": "EUR"},
        {"rtWellKnownName": "demo-energy-price-feed-in", "price": Decimal("0.10"), "currency": "EUR"},
    ]
    vorschau = berechne_euro_vorschau(kunden, preise)
    assert kunden[0]["verbrauch_eur"] == Decimal("0.05")
    assert kunden[0]["erzeugung_eur"] is None
    assert kunden[1]["erzeugung_eur"] == Decimal("0.12")
    assert vorschau["summen_eur"] == {"verbrauch": Decimal("0.10"), "erzeugung": Decimal("0.12")}


def test_fehlende_oder_mehrdeutige_preise_lassen_betraege_offen():
    kunden = [{"verbrauch_kwh": Decimal(5), "erzeugung_kwh": Decimal(2)}]
    tarif = {"rtWellKnownName": "demo-energy-price-consumption", "price": Decimal("0.18"), "currency": "EUR"}
    vorschau = berechne_euro_vorschau(kunden, [tarif, tarif])
    assert kunden[0]["verbrauch_eur"] is None and kunden[0]["erzeugung_eur"] is None
    assert vorschau["summen_eur"] == {"verbrauch": None, "erzeugung": None}


def test_grundabrechnung_teilt_dashboard_zugriff(monkeypatch):
    abrechnung = Mock(return_value={"datum": "2026-10-24", "kunden": [{"kundennummer": "DEMO"}]})
    monkeypatch.setattr(main, "lade_grundabrechnung", abrechnung)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "CLIENT_ID", "test")
    monkeypatch.setattr(main, "CLIENT_SECRET", "test")
    monkeypatch.setattr(main, "token", lambda: "test")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")

    with TestClient(main.app) as client:
        assert client.get(URL).status_code == 404
        monkeypatch.setitem(
            main.app.dependency_overrides, main.authentifiziere_benutzer,
            lambda: Benutzer("mitglied", Rolle.MITGLIED, set(), "eg-aa"),
        )
        assert client.get(URL).status_code == 403
        abrechnung.assert_not_called()
        monkeypatch.setitem(
            main.app.dependency_overrides, main.authentifiziere_benutzer,
            lambda: Benutzer("admin", Rolle.ADMIN, set(), "eg-aa"),
        )
        assert client.get(URL).json()["kunden"] == [{"kundennummer": "DEMO"}]
        abrechnung.assert_called_once()


def test_kundenverlauf_verwendet_json_und_adminrolle(monkeypatch):
    abrechnung = Mock(return_value={"kundennummer": "DEMO", "tage": []})
    for name, wert in {
        "lade_grundabrechnung": abrechnung, "TENANT": "eg-aa", "CLIENT_ID": "test",
        "CLIENT_SECRET": "test", "token": lambda: "test",
    }.items():
        monkeypatch.setattr(main, name, wert)
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
    route = "/dashboard/api/grundabrechnung/kundenverlauf"
    daten = {"datum": "2026-10-24", "kundennummer": "DEMO"}
    with TestClient(main.app) as client:
        assert client.post(route, json=daten).status_code == 404
        overrides = main.app.dependency_overrides
        monkeypatch.setitem(overrides, main.authentifiziere_benutzer,
                            lambda: Benutzer("mitglied", Rolle.MITGLIED, set(), "eg-aa"))
        assert client.post(route, json=daten).status_code == 403
        monkeypatch.setitem(overrides, main.authentifiziere_benutzer,
                            lambda: Benutzer("admin", Rolle.ADMIN, set(), "eg-aa"))
        bisher = client.get("/dashboard/api/grundabrechnung", params=daten)
        assert bisher.status_code == 422 and "DEMO" not in bisher.text
        assert client.post(route, params=daten).status_code == 422
        abrechnung.assert_not_called()
        antwort = client.post(route, json=daten)
        assert antwort.status_code == 200 and antwort.json() == abrechnung.return_value
        assert antwort.headers["Cache-Control"] == "no-store"
        abrechnung.assert_called_once_with(dt.date(2026, 10, 24),
                                           f"{main.ASSETS_URL}/tenants/eg-aa/GraphQL",
                                           "test", main.ARCHIVE_ID, "DEMO")

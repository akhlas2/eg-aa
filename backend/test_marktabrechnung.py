import datetime as dt
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
import psycopg
from fastapi.testclient import TestClient

import grundabrechnung
import main
import tagessummen_db
from marktabrechnung import IMCTagesabschluss, TEST_EG, berechne_marktabrechnung, simuliere_marktabrechnung, verteile_cent
from permissions import Benutzer, Rolle

TAG = dt.date(2026, 10, 24)


def test_centrest_bleibt_exakt_und_deterministisch():
    assert verteile_cent(Decimal("0.02"), dict.fromkeys(("C", "A", "B"), Decimal("1.234"))) == {
        "A": Decimal("0.01"), "B": Decimal("0.01"), "C": Decimal("0.00"),
    }


@pytest.mark.parametrize("aenderung", [
    {"energyCommunityId": uuid4()},
    {"positionId": uuid4()},
    {"deliveryDate": TAG + dt.timedelta(days=1)},
    {"direction": "PLATFORM_BUYS"},
    {"amountEur": Decimal("0.01")},
    None,
])
def test_ungueltige_oder_doppelte_geschaefte_werden_abgewiesen(aenderung):
    ergebnis = simuliere_marktabrechnung(TAG, "kauf", [], False)
    erstes, zweites = ergebnis["geschaefte"]
    zweites = erstes if aenderung is None else zweites.model_copy(update=aenderung)
    with pytest.raises(ValueError, match="Handelsabschluss"):
        berechne_marktabrechnung(TAG, "kauf", TEST_EG, erstes.positionId, [erstes, zweites], [], False)


def test_kein_ueberschuss_oder_offene_zuordnung_bucht_nichts():
    ohne_ueberschuss = [{"kundennummer": "A", "markt_basis_kwh": Decimal(0)}]
    verkauf = simuliere_marktabrechnung(TAG, "verkauf", ohne_ueberschuss, False)
    assert verkauf["status"] == "keine_messbasis"
    assert verkauf["anteile"] == []
    assert simuliere_marktabrechnung(TAG, "kauf", ohne_ueberschuss, True)["status"] == "messbasis_unvollstaendig"


@pytest.fixture
def testmesswerte(monkeypatch):
    def liste(*items):
        return {"items": list(items), "totalCount": len(items), "pageInfo": {"hasNextPage": False}}

    def punkt(nummer, typ="punkt"):
        return {"rtId": f"{typ}-{nummer}", "name": f"{typ}-{nummer}", "state": "ACTIVE",
                "periods": liste(), "parent": liste({"rtId": f"anlage-{nummer}"})}

    verbrauch = (
        (grundabrechnung.GESAMTVERBRAUCH, 3), (grundabrechnung.VERBRAUCH, 1),
        (grundabrechnung.ANGEBOT, 2), (grundabrechnung.UEBERSCHUSS, 1),
    )
    erzeugung = (
        (grundabrechnung.GESAMTVERBRAUCH, 7), (grundabrechnung.VERBRAUCH, 1),
        (grundabrechnung.ANGEBOT, 4), (grundabrechnung.UEBERSCHUSS, 3),
    )
    messdaten = {(str(nummer), code): wert for nummer, reihen in enumerate((verbrauch, erzeugung), 1) for code, wert in reihen}
    daten = {
        "energyCommunityCustomer": liste(*[
            {"rtId": nummer, "customerNumber": nummer, "facilities": liste({"rtId": f"anlage-{nummer}"})}
            for nummer in ("1", "2")
        ]),
        "energyCommunityConsumer": liste(punkt("1"), punkt("2")),
        "energyCommunityProducer": liste(punkt("1", "erzeuger"), punkt("2", "erzeuger")),
        "energyCommunityEnergyPrice": liste(),
        "basicEnergyEnergyMeasurement": liste(*[
            {"rtId": (nummer, code), "obisCode": code, "parent": liste({
                "rtId": f"{'punkt' if code in (grundabrechnung.GESAMTVERBRAUCH, grundabrechnung.VERBRAUCH) else 'erzeuger'}-{nummer}",
            })}
            for nummer, code in messdaten
        ]),
    }
    qualitaet = {}

    def lade_reihe(abfrage, archiv, anker_id, *, von, bis, intervalle):
        if anker_id is None:
            return {}
        wert = Decimal(messdaten[anker_id])
        werte = dict.fromkeys(intervalle, (wert, "L1"))
        if anker_id in qualitaet:
            werte[min(intervalle)] = (wert, qualitaet[anker_id])
        return werte

    monkeypatch.setattr(grundabrechnung, "octomesh_abfrage", Mock(return_value={"runtime": daten}))
    monkeypatch.setattr(grundabrechnung, "lade_messreihe", lade_reihe)
    monkeypatch.setattr(main, "TENANT", "eg-aa")
    monkeypatch.setattr(main, "CLIENT_ID", "test")
    monkeypatch.setattr(main, "CLIENT_SECRET", "test")
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setattr(main, "token", lambda: "test")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    return qualitaet


@pytest.mark.parametrize(("seite", "betragsanteile", "basis", "menge"), [
    ("kauf", [3.50, 10.50], [192, 576], 100),
    ("verkauf", [2, 6], [96, 288], 80),
])
def test_tagesabrechnung_verbindet_testgeschaefte_mit_messbasis(testmesswerte, seite, betragsanteile, basis, menge):
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        url = f"/dashboard/api/grundabrechnung?datum={TAG}"
        normal = client.get(url).json()
        assert "marktabrechnung" not in normal
        antwort = client.get(f"{url}&markt_test={seite}")
        assert antwort.status_code == 200
    ergebnis = antwort.json()
    markt = ergebnis["marktabrechnung"]
    assert markt["status"] == "zugeordnet"
    assert markt["menge_kwh"] == menge
    assert [anteil["basis_kwh"] for anteil in markt["anteile"]] == basis
    assert [anteil["betrag_eur"] for anteil in markt["anteile"]] == betragsanteile
    assert sum(Decimal(geschaeft["amountEur"]) for geschaeft in markt["geschaefte"]) == sum(betragsanteile)
    assert ergebnis["euro_vorschau"] == normal["euro_vorschau"]


def test_l3_in_marktbasis_haelt_anteile_offen(testmesswerte):
    testmesswerte[("1", grundabrechnung.GESAMTVERBRAUCH)] = "L3"
    daten = grundabrechnung.lade_grundabrechnung(TAG, "https://beispiel.test", "lokal", "archiv", markt_test="kauf")
    assert daten["marktabrechnung"]["status"] == "messbasis_unvollstaendig"
    assert daten["marktabrechnung"]["anteile"] == []
    assert daten["marktabrechnung"]["vorlaeufige_anteile"] == [
        {"kundennummer": "2", "basis_kwh": Decimal(576), "betrag_eur": Decimal("14.00")},
    ]
    assert daten["kunden"][0]["verbrauch_kwh"] == 96
    assert daten["zaehlpunktbefunde"] == [
        {"zaehlpunkt": "punkt-1", "kundennummer": "1", "seite": "verbrauch",
         "status": "messluecke", "fehlend": 0, "ausgeschlossen": 1},
    ]


def test_neuer_zaehlpunkt_ohne_teilnahme_blockiert_markt_nicht(testmesswerte):
    punkte = grundabrechnung.octomesh_abfrage.return_value["runtime"]["energyCommunityConsumer"]
    punkte["items"].append({**punkte["items"][0], "rtId": "neu", "name": "Testzählpunkt", "state": "NEW"})
    punkte["totalCount"] += 1
    daten = grundabrechnung.lade_grundabrechnung(TAG, "https://beispiel.test", "lokal", "archiv", markt_test="kauf")
    assert daten["marktabrechnung"]["status"] == "zugeordnet"
    assert len(daten["marktabrechnung"]["anteile"]) == 2
    assert daten["zaehlpunktbefunde"] == [
        {"zaehlpunkt": "Testzählpunkt", "kundennummer": "1", "seite": "verbrauch", "status": "keine_teilnahme"},
    ]


@pytest.mark.parametrize(("typ", "richtung", "netto", "abweichung"), [
    ("DEMAND", "PLATFORM_SELLS", -100, 40),
    ("OFFER", "PLATFORM_BUYS", 100, -160),
])
@pytest.mark.parametrize("ist_status", ["vollstaendig", "nicht_importiert", "unvollstaendig", "abruf_fehler"])
def test_grundabrechnung_verwendet_betraege_und_position_aus_imc(
    testmesswerte, monkeypatch, typ, richtung, netto, abweichung, ist_status,
):
    position = uuid4()
    abschluss = IMCTagesabschluss.model_validate({
        "status": "abgeschlossen", "lokal": True,
        "position": {"id": position, "energyCommunityId": TEST_EG, "deliveryDate": TAG,
                     "intervalStart": None, "type": typ, "quantityKwh": 100, "status": "PROCESSED"},
        "geschaefte": [
            {"id": uuid4(), "energyCommunityId": TEST_EG, "deliveryDate": TAG, "positionId": position,
             "intervalStart": None, "direction": richtung, "fromReserve": False, "quantityKwh": 50,
             "priceEurPerKwh": "0.20", "amountEur": "10.00", "createdAt": "2026-10-24T11:00:00Z"},
        ],
    })
    monkeypatch.setattr(main, "lade_imc_tagesabschluss", Mock(return_value=abschluss))
    register = [
        (TAG, grundabrechnung.GESAMTVERBRAUCH, Decimal("200"), 0, True),
        (TAG, grundabrechnung.VERBRAUCH, Decimal("120"), 0, True),
        (TAG, grundabrechnung.ANGEBOT, Decimal("140"), 0, True),
        (TAG, grundabrechnung.UEBERSCHUSS, Decimal("20"), 0, True),
    ]
    abfrage = Mock(
        return_value={"nicht_importiert": [], "unvollstaendig": register[:-1]}.get(ist_status, register),
        side_effect=psycopg.OperationalError if ist_status == "abruf_fehler" else None,
    )
    monkeypatch.setattr(tagessummen_db, "lade_register", abfrage)
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        antwort = client.get(f"/dashboard/api/grundabrechnung?datum={TAG}&markt_abschluss=true")
    assert antwort.status_code == 200
    ergebnis = antwort.json()["marktabrechnung"]
    assert ergebnis["modus"] == "imc_test"
    assert ergebnis["positions_id"] == str(position)
    assert ergebnis["positionsmenge_kwh"] == 100
    assert ergebnis["positionsnetto_kwh"] == netto
    assert ergebnis["menge_kwh"] == 50
    assert ergebnis["status"] == "zugeordnet"
    assert [eintrag["betrag_eur"] for eintrag in ergebnis["anteile"]] == [2.50, 7.50]
    abfrage.assert_called_once_with("eg-aa", TAG, TAG)
    if ist_status == "vollstaendig":
        assert ergebnis["positionsvergleich"] == {
            "status": ist_status, "ist_kwh": -60, "ist_position": "DEMAND",
            "differenz_kwh": abweichung, "absolute_abweichung_kwh": abs(abweichung),
        }
    else:
        assert ergebnis["positionsvergleich"] == {"status": ist_status}


def test_offener_markt_hat_keinen_positionsvergleich(testmesswerte, monkeypatch):
    abschluss = IMCTagesabschluss(status="markt_offen", lokal=True)
    monkeypatch.setattr(main, "lade_imc_tagesabschluss", Mock(return_value=abschluss))
    vergleich = Mock()
    monkeypatch.setattr(main, "lade_ist_vergleich", vergleich)
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        antwort = client.get(f"/dashboard/api/grundabrechnung?datum={TAG}&markt_abschluss=true")
    assert antwort.status_code == 200
    assert "positionsvergleich" not in antwort.json()["marktabrechnung"]
    vergleich.assert_not_called()


def test_teilnehmender_zaehlpunkt_ohne_verbrauchsregister_bleibt_fehlend(testmesswerte):
    daten = grundabrechnung.octomesh_abfrage.return_value["runtime"]
    anker = daten["basicEnergyEnergyMeasurement"]
    anker["items"] = [reihe for reihe in anker["items"]
                      if reihe["rtId"] != ("1", grundabrechnung.GESAMTVERBRAUCH)]
    anker["totalCount"] -= 1
    abrechnung = grundabrechnung.lade_grundabrechnung(TAG, "https://beispiel.test", "lokal", "archiv", markt_test="kauf")
    assert abrechnung["marktabrechnung"]["status"] == "messbasis_unvollstaendig"
    assert abrechnung["zaehlpunktbefunde"][0]["fehlend"] == 96


def test_kundenverlauf_beginnt_mit_teilnahmezeitpunkt(testmesswerte):
    daten = grundabrechnung.octomesh_abfrage.return_value["runtime"]
    for quelle in ("energyCommunityConsumer", "energyCommunityProducer"):
        daten[quelle]["items"][0]["periods"] = {
            "items": [{"timeRange": {"from": "2026-10-24T12:00:00+02:00", "to": "2026-11-01T00:00:00+01:00"}}],
            "totalCount": 1, "pageInfo": {"hasNextPage": False},
        }
    verlauf = grundabrechnung.lade_grundabrechnung(TAG, "https://beispiel.test", "lokal", "archiv", "1")
    vorher, beginn = verlauf["tage"][-2:]
    assert vorher["gesamtverbrauch_kwh"] is None
    assert vorher["fehlend"] == 0
    assert beginn["gesamtverbrauch_kwh"] == 144
    assert beginn["verbrauch_kwh"] == 48
    assert beginn["erzeugung_kwh"] == 48
    assert beginn["fehlend"] == 0


def test_beispielwerte_sind_getrennt_von_octomesh(monkeypatch):
    lade_grundabrechnung = Mock()
    monkeypatch.setattr(main, "lade_grundabrechnung", lade_grundabrechnung)
    monkeypatch.setattr(main, "API_KEY", "test")
    monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        url = f"/dashboard/api/grundabrechnung?datum={TAG}&markt_basis=beispiel"
        assert client.get(url).status_code == 422
        antwort = client.get(f"{url}&markt_test=kauf")
    assert antwort.status_code == 200
    ergebnis = antwort.json()
    assert set(ergebnis) == {"marktabrechnung"}
    assert ergebnis["marktabrechnung"]["messbasis"] == "Beispieldaten"
    assert ergebnis["marktabrechnung"]["anteile"] == [
        {"kundennummer": "Beispiel A", "basis_kwh": 30, "betrag_eur": 4.20},
        {"kundennummer": "Beispiel B", "basis_kwh": 70, "betrag_eur": 9.80},
    ]
    lade_grundabrechnung.assert_not_called()


def test_marktvorschau_bleibt_auf_lokale_admins_beschraenkt(monkeypatch):
    url = f"/dashboard/api/grundabrechnung?datum={TAG}&markt_test=kauf"
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client:
        monkeypatch.setenv("DASHBOARD_DEV_MODE", "0")
        monkeypatch.setitem(
            main.app.dependency_overrides, main.authentifiziere_benutzer,
            lambda: Benutzer("admin", Rolle.ADMIN, set(), "eg-aa"),
        )
        monkeypatch.setattr(main, "TENANT", "eg-aa")
        assert client.get(url).status_code == 404
        assert client.get(f"{url}&markt_basis=beispiel").status_code == 404
        monkeypatch.setenv("DASHBOARD_DEV_MODE", "1")
        monkeypatch.setitem(
            main.app.dependency_overrides, main.authentifiziere_benutzer,
            lambda: Benutzer("mitglied", Rolle.MITGLIED, set(), "eg-aa"),
        )
        assert client.get(url).status_code == 403
        assert client.get(f"{url}&markt_basis=beispiel").status_code == 403

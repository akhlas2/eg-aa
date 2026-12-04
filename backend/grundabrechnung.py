"""Viertelstundenbasierte Grundabrechnung der EG in kWh."""

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from functools import partial

import httpx

from data_quality import ZEITZONE

VERBRAUCH = "1-1:2.9.0 G.03"
GESAMTVERBRAUCH = "1-1:1.9.0 G.01"
ANGEBOT = "1-1:2.9.0 G.01T"
UEBERSCHUSS = "1-1:2.9.0 P.01T"
ABRECHENBAR = {"L1", "L2"}


class KundeNichtGefunden(LookupError):
    """Die Kundennummer fehlt oder ist im Mandanten mehrdeutig."""


ANKER_FRAGMENT = """
fragment MessdatenAnker on RuntimeModelQuery {
  basicEnergyEnergyMeasurement(first: 100) {
    totalCount pageInfo { hasNextPage }
    items {
      rtId obisCode
      parent(ckTypeIds: ["EnergyCommunity/Consumer", "EnergyCommunity/Producer"], first: 2) {
        totalCount items { ... on EnergyCommunityConsumer { rtId } ... on EnergyCommunityProducer { rtId } }
      }
    }
  }
}
"""

ANKER_ABFRAGE = "{ runtime { ...MessdatenAnker } }" + ANKER_FRAGMENT

STAMMDATEN = """
{ runtime {
  energyCommunityEnergyPrice(first: 100) {
    totalCount pageInfo { hasNextPage }
    items { rtWellKnownName price currency }
  }
  energyCommunityCustomer(first: 100) {
    totalCount pageInfo { hasNextPage }
    items {
      rtId customerNumber
      facilities(ckTypeIds: ["Basic.Energy/OperatingFacility"], first: 100) {
        totalCount pageInfo { hasNextPage }
        items { ... on BasicEnergyOperatingFacility { rtId } }
      }
    }
  }
  energyCommunityConsumer(first: 100) {
    totalCount pageInfo { hasNextPage }
    items { ...Verbraucher }
  }
  energyCommunityProducer(first: 100) {
    totalCount pageInfo { hasNextPage }
    items { ...Erzeuger }
  }
  ...MessdatenAnker
} }
fragment Verbraucher on EnergyCommunityConsumer {
  rtId
  parent(ckTypeIds: ["Basic.Energy/OperatingFacility"], first: 2) {
    totalCount items { ... on BasicEnergyOperatingFacility { rtId } }
  }
}
fragment Erzeuger on EnergyCommunityProducer {
  rtId
  parent(ckTypeIds: ["Basic.Energy/OperatingFacility"], first: 2) {
    totalCount items { ... on BasicEnergyOperatingFacility { rtId } }
  }
}
""" + ANKER_FRAGMENT

MESSWERTE = """
query($archiv: OctoObjectId!, $anker: [OctoObjectId!], $von: DateTime, $bis: DateTime, $nach: String) {
  streamData { transientStreamDataQuery {
    simple(archiveRtId: $archiv, rtIds: $anker, first: 1,
           columnPaths: ["Amount.Value", "Amount.Unit", "DataQuality"],
           sortOrder: [{ attributePath: "window_start", sortOrder: ASCENDING },
                       { attributePath: "rtId", sortOrder: ASCENDING }],
           arg: { from: $von, to: $bis, queryMode: DEFAULT }) {
      items { rows(first: 1000, after: $nach) {
        totalCount pageInfo { hasNextPage endCursor }
        items { timestamp cells(first: 10) { items { attributePath value } } }
      } }
    }
  } }
}
"""


def vollstaendige_liste(verbindung: dict) -> list:
    items = verbindung["items"]
    if verbindung["pageInfo"]["hasNextPage"] or len(items) != verbindung["totalCount"]:
        raise ValueError("Unvollständige OctoMesh-Ergebnisliste")
    return items


def einziger_verweis(verbindung: dict) -> str:
    (eintrag,) = verbindung["items"]
    if verbindung["totalCount"] != 1 or not eintrag["rtId"]:
        raise ValueError("Uneindeutige Stammdatenzuordnung")
    return eintrag["rtId"]


def summiere_intervalle(intervalle, reihen) -> dict:
    """Je Intervall genau eine Menge buchen oder den Ausschluss zählen."""
    summe = Decimal(0)
    beruecksichtigt = fehlen = ausgeschlossen = 0
    for zeit in intervalle:
        werte = [reihe.get(zeit) for reihe in reihen]
        if any(wert is None for wert in werte):
            fehlen += 1
        elif any(qualitaet not in ABRECHENBAR for _, qualitaet in werte):
            ausgeschlossen += 1
        else:
            menge = werte[0][0]
            if len(werte) == 2:
                menge -= werte[1][0]
            if menge < 0:
                raise ValueError("Überschuss übersteigt angebotene Erzeugung")
            summe += menge
            beruecksichtigt += 1
    return {
        "kwh": summe if beruecksichtigt else None,
        "beruecksichtigt": beruecksichtigt,
        "fehlend": fehlen,
        "ausgeschlossen": ausgeschlossen,
    }


def berechne_euro_vorschau(kunden: list[dict], preise: list[dict]) -> dict:
    """Bewertet Tagesmengen mit den aktuell hinterlegten EG-AA-Demopreisen."""
    tarife = {}
    summen = {}
    for seite, name in (
        ("verbrauch", "demo-energy-price-consumption"),
        ("erzeugung", "demo-energy-price-feed-in"),
    ):
        treffer = [objekt for objekt in preise if objekt["rtWellKnownName"] == name]
        tarif = None
        if len(treffer) == 1 and treffer[0]["currency"] == "EUR":
            preis = Decimal(str(treffer[0]["price"]))
            if preis.is_finite() and preis >= 0:
                tarif = preis
        tarife[seite] = tarif

        betraege = []
        for kunde in kunden:
            menge = kunde[f"{seite}_kwh"]
            betrag = None
            if tarif is not None and menge is not None:
                betrag = (menge * tarif).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                betraege.append(betrag)
            kunde[f"{seite}_eur"] = betrag
        summen[seite] = sum(betraege, Decimal(0)) if betraege else None
    return {"tarife_eur_pro_kwh": tarife, "summen_eur": summen}


def octomesh_abfrage(client, url, query, variablen=None):
    antwort = client.post(url, json={"query": query, "variables": variablen})
    antwort.raise_for_status()
    payload = antwort.json(parse_float=Decimal)
    if payload.get("errors"):
        raise ValueError("OctoMesh-Abfrage fehlgeschlagen")
    return payload["data"]


def lade_messreihe(abfrage, archiv, anker_id, von, bis, intervalle):
    if anker_id is None:
        return {}
    variablen = {
        "archiv": archiv, "anker": [anker_id],
        "von": von.isoformat(), "bis": bis.isoformat(),
    }
    werte = {}
    cursor = None
    while True:
        ergebnis = abfrage(MESSWERTE, {**variablen, "nach": cursor})
        reihen = ergebnis["streamData"]["transientStreamDataQuery"]["simple"]["items"]
        if not reihen and cursor is None:
            return {}
        (reihe,) = reihen
        zeilen = reihe["rows"]
        for zeile in zeilen["items"]:
            zeit = dt.datetime.fromisoformat(zeile["timestamp"])
            felder = {z["attributePath"]: z["value"] for z in zeile["cells"]["items"]}
            menge = Decimal(str(felder["Amount.Value"]))
            if zeit not in intervalle or zeit in werte or felder["Amount.Unit"] != "KWh":
                raise ValueError("Ungültiges Messintervall oder ungültige Einheit")
            if not menge.is_finite() or menge < 0:
                raise ValueError("Ungültige Energiemenge")
            werte[zeit] = (menge, felder["DataQuality"])
        seite = zeilen["pageInfo"]
        if not seite["hasNextPage"]:
            if len(werte) != zeilen["totalCount"]:
                raise ValueError("Unvollständige OctoMesh-Ergebnisliste")
            return werte
        if not zeilen["items"] or not seite["endCursor"] or cursor == seite["endCursor"]:
            raise ValueError("OctoMesh-Seitennavigation ohne Fortschritt")
        cursor = seite["endCursor"]


def lade_grundabrechnung(
    datum: dt.date, url: str, token: str, archiv: str, kundennummer: str | None = None,
) -> dict:
    """Lädt einen Abrechnungstag oder 30 Tage für genau einen Kunden."""
    erster_tag = datum - dt.timedelta(days=29) if kundennummer is not None else datum
    von = dt.datetime.combine(erster_tag, dt.time.min, ZEITZONE).astimezone(dt.timezone.utc)
    bis = dt.datetime.combine(datum + dt.timedelta(days=1), dt.time.min, ZEITZONE).astimezone(dt.timezone.utc)
    schritt = dt.timedelta(minutes=15)
    intervalle = {von + i * schritt for i in range(1, (bis - von) // schritt + 1)}
    tage = {}
    for zeit in sorted(intervalle):
        tag = (zeit - schritt).astimezone(ZEITZONE).date()
        tage.setdefault(tag, []).append(zeit)

    with httpx.Client(timeout=10, headers={"Authorization": f"Bearer {token}"}) as client:
        abfrage = partial(octomesh_abfrage, client, url)

        daten = abfrage(STAMMDATEN)["runtime"]
        kunden = {
            kunde["rtId"]: {
                "kundennummer": kunde["customerNumber"] or kunde["rtId"],
                "verbrauch": [],
                "erzeugung": [],
            }
            for kunde in vollstaendige_liste(daten["energyCommunityCustomer"])
        }
        if kundennummer is not None:
            kunden = {kennung: kunde for kennung, kunde in kunden.items() if kunde["kundennummer"] == kundennummer}
            if len(kunden) != 1:
                raise KundeNichtGefunden("Kunde nicht eindeutig gefunden")
            verlauf = {tag: {"verbrauch": [], "erzeugung": [], "gesamtverbrauch": []} for tag in tage}
        anlagen = {}
        for kunde in daten["energyCommunityCustomer"]["items"]:
            for anlage in vollstaendige_liste(kunde["facilities"]):
                anlagen_id = anlage["rtId"]
                if anlagen_id in anlagen:
                    raise ValueError("Anlage mehrfach zugeordnet")
                anlagen[anlagen_id] = kunde["rtId"]

        anker = {}
        for messreihe in vollstaendige_liste(daten["basicEnergyEnergyMeasurement"]):
            register = messreihe["obisCode"]
            if register in (VERBRAUCH, ANGEBOT, UEBERSCHUSS) or (
                kundennummer is not None and register == GESAMTVERBRAUCH
            ):
                schluessel = (einziger_verweis(messreihe["parent"]), register)
                if schluessel in anker:
                    raise ValueError("Abrechnungsregister mehrfach zugeordnet")
                anker[schluessel] = messreihe["rtId"]

        lade_reihe = partial(lade_messreihe, abfrage, archiv, von=von, bis=bis, intervalle=intervalle)
        ohne_kunde = mit_abrechnungsregister = 0

        for quelle, seite, register in (
            ("energyCommunityConsumer", "verbrauch", (VERBRAUCH,)),
            ("energyCommunityProducer", "erzeugung", (ANGEBOT, UEBERSCHUSS)),
        ):
            for punkt in vollstaendige_liste(daten[quelle]):
                kunde_id = anlagen.get(einziger_verweis(punkt["parent"]))
                if kunde_id is None:
                    ohne_kunde += 1
                    mit_abrechnungsregister += any((punkt["rtId"], code) in anker for code in register)
                    continue
                if kunde_id not in kunden:
                    continue
                reihen = [lade_reihe(anker.get((punkt["rtId"], r))) for r in register]
                if kundennummer is None:
                    kunden[kunde_id][seite].append(summiere_intervalle(intervalle, reihen))
                else:
                    if seite == "verbrauch":
                        gesamtverbrauch = lade_reihe(anker.get((punkt["rtId"], GESAMTVERBRAUCH)))
                    for tag, zeiten in tage.items():
                        verlauf[tag][seite].append(summiere_intervalle(zeiten, reihen))
                        if seite == "verbrauch":
                            verlauf[tag]["gesamtverbrauch"].append(summiere_intervalle(zeiten, [gesamtverbrauch]))

    if kundennummer is not None:
        return {
            "kundennummer": kundennummer,
            "tage": [
                {
                    "datum": tag.isoformat(),
                    "gesamtverbrauch_kwh": vollstaendiger_gesamtverbrauch(mengen["gesamtverbrauch"]),
                    **abrechnungszeile(mengen),
                }
                for tag, mengen in verlauf.items()
            ],
        }
    ausgabe = []
    for kunde in kunden.values():
        if not (kunde["verbrauch"] or kunde["erzeugung"]):
            continue
        ausgabe.append({"kundennummer": kunde["kundennummer"], **abrechnungszeile(kunde)})
    preise = vollstaendige_liste(daten["energyCommunityEnergyPrice"])
    vorschau = berechne_euro_vorschau(ausgabe, preise)
    return {
        "datum": datum.isoformat(),
        "kunden": sorted(ausgabe, key=lambda zeile: zeile["kundennummer"]),
        "euro_vorschau": vorschau,
        "zuordnungshinweis": {
            "zaehlpunkte_ohne_kunde": ohne_kunde,
            "davon_mit_abrechnungsregister": mit_abrechnungsregister,
        },
    }


def vollstaendiger_gesamtverbrauch(werte: list[dict]) -> Decimal | None:
    if not werte or any(wert["fehlend"] or wert["ausgeschlossen"] for wert in werte):
        return None
    return sum((wert["kwh"] for wert in werte), Decimal(0))


def abrechnungszeile(kunde: dict) -> dict:
    zeile = {}
    for seite in ("verbrauch", "erzeugung"):
        mengen = [eintrag["kwh"] for eintrag in kunde[seite] if eintrag["kwh"] is not None]
        zeile[f"{seite}_kwh"] = sum(mengen) if mengen else None
    for status in ("beruecksichtigt", "fehlend", "ausgeschlossen"):
        zeile[status] = sum(eintrag[status] for seite in ("verbrauch", "erzeugung") for eintrag in kunde[seite])
    return zeile

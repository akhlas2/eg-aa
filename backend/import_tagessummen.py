"""Importiert Wiener Liefertage aus OctoMesh nach lokalem PostgreSQL."""

import argparse
import datetime as dt
import logging
import time
from decimal import Decimal
from functools import partial

import httpx
import psycopg

from data_quality import erwartete_intervalle, tagesfenster
from grundabrechnung import (
    ABRECHENBAR,
    ANKER_ABFRAGE,
    einziger_verweis,
    lade_messreihe,
    octomesh_abfrage,
    summiere_intervalle,
    vollstaendige_liste,
)
from main import ARCHIVE_ID, ASSETS_URL, TENANT, token
from tagessummen_db import IMPORTSTATUS_SCHEMA, IMPORTSTATUS_SPEICHERN, verbinde_tagessummen

IMPORT_FEHLER = (httpx.HTTPError, psycopg.Error, RuntimeError, ValueError, TypeError, KeyError, ArithmeticError)
IMPORTZEIT_UTC = dt.time(20, 30)
KORREKTURTAGE = 7


SCHEMA = """
CREATE TABLE IF NOT EXISTS tagessummen (
    mandant text NOT NULL,
    liefertag date NOT NULL,
    zaehlpunkt text NOT NULL,
    register text NOT NULL,
    anker text NOT NULL,
    kwh numeric,
    kwh_l1_l2 numeric,
    gelesen integer NOT NULL,
    fehlend integer NOT NULL,
    ausgeschlossen integer NOT NULL,
    PRIMARY KEY (mandant, liefertag, zaehlpunkt, register)
)
"""

UPSERT = """
INSERT INTO tagessummen
    (mandant, liefertag, zaehlpunkt, register, anker, kwh, kwh_l1_l2, gelesen, fehlend, ausgeschlossen)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (mandant, liefertag, zaehlpunkt, register) DO UPDATE SET
    anker = EXCLUDED.anker,
    kwh = EXCLUDED.kwh,
    kwh_l1_l2 = EXCLUDED.kwh_l1_l2,
    gelesen = EXCLUDED.gelesen,
    fehlend = EXCLUDED.fehlend,
    ausgeschlossen = EXCLUDED.ausgeschlossen
WHERE tagessummen IS DISTINCT FROM EXCLUDED
"""

TAGESSUMMEN_ABFRAGE = """
query($archiv: OctoObjectId!, $anker: [OctoObjectId!], $von: DateTime!, $bis: DateTime!) {
  streamData { transientStreamDataQuery {
    groupingAggregation(archiveRtId: $archiv, rtIds: $anker, first: 1,
      groupByColumnPaths: ["rtId", "ObisCode", "DataQuality", "Amount.Unit"],
      columnPaths: [
        { attributePath: "Amount.Value", aggregationType: SUM },
        { attributePath: "Amount.Value", aggregationType: COUNT },
        { attributePath: "Amount.Value", aggregationType: MIN }
      ],
      arg: { from: $von, to: $bis, queryMode: DEFAULT }) {
      items { rows(first: 250) {
        totalCount pageInfo { hasNextPage }
        items { cells(first: 10) { items { attributePath value } } }
      } }
    }
  } }
}
"""


def lade_tag(datum):
    von, bis = tagesfenster(datum)
    schritt = dt.timedelta(minutes=15)
    intervalle = {von + i * schritt for i in range(1, (bis - von) // schritt + 1)}

    url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
    with httpx.Client(timeout=10, headers={"Authorization": f"Bearer {token()}"}) as client:
        abfrage = partial(octomesh_abfrage, client, url)
        daten = abfrage(ANKER_ABFRAGE)["runtime"]
        anker = vollstaendige_liste(daten["basicEnergyEnergyMeasurement"])
        if not anker:
            raise ValueError("OctoMesh liefert keine Messreihen für den Mandanten")

        datensaetze = []
        schluessel = set()
        for reihe in anker:
            punkt = einziger_verweis(reihe["parent"])
            register = reihe["obisCode"]
            if not register or (punkt, register) in schluessel:
                raise ValueError("Register fehlt oder ist mehrfach zugeordnet")
            schluessel.add((punkt, register))
            werte = lade_messreihe(abfrage, ARCHIVE_ID, reihe["rtId"], von, bis, intervalle)
            qualitaet = summiere_intervalle(intervalle, [werte])
            datensaetze.append((
                TENANT, datum, punkt, register, reihe["rtId"],
                sum(menge for menge, _ in werte.values()) if werte else None,
                qualitaet["kwh"], len(werte), qualitaet["fehlend"], qualitaet["ausgeschlossen"],
            ))
    return datensaetze


def importiere_zeitraum(von, bis, *, automatisch=False):
    with verbinde_tagessummen() as db:
        for offset in range((bis - von).days + 1):
            datum = von + dt.timedelta(days=offset)
            with db.transaction():
                db.execute("SELECT pg_advisory_xact_lock(hashtext('eg-aa-tagessummen'))")
                db.execute(SCHEMA)
                db.execute(IMPORTSTATUS_SCHEMA)
                datensaetze = lade_tag(datum)
                with db.cursor() as cursor:
                    cursor.executemany(UPSERT, datensaetze)
                    geaendert = cursor.rowcount
                gelesen = sum(zeile[7] for zeile in datensaetze)
                fehlend = sum(zeile[8] for zeile in datensaetze)
                db.execute(IMPORTSTATUS_SPEICHERN, (TENANT, datum, gelesen, fehlend))
                if automatisch and datum == bis:
                    db.execute(
                        "UPDATE importstatus SET automatisch_bis = %s WHERE mandant = %s",
                        (bis, TENANT),
                    )
            print(f"{datum} · {len(datensaetze)} Registerreihen · {gelesen} Werte · {fehlend} fehlen · {geaendert} Zeilen geändert", flush=True)


def aggregierte_tagessummen(datum, anker, gruppen):
    erwartet = erwartete_intervalle(datum)
    summen = {}
    for zeile in gruppen:
        gruppenwerte = {z["attributePath"]: z["value"] for z in zeile["cells"]["items"]}
        nummer = gruppenwerte["rtId"]
        if nummer not in anker or gruppenwerte["ObisCode"] != anker[nummer][1]:
            raise ValueError("Abweichende Registerzuordnung im historischen Archiv")
        anzahl = int(gruppenwerte["amountvalue_count"])
        if not anzahl:
            continue
        summe = Decimal(str(gruppenwerte["amountvalue_sum"]))
        minimum = Decimal(str(gruppenwerte["amountvalue_min"]))
        if gruppenwerte["Amount.Unit"] != "KWh" or not summe.is_finite() or not minimum.is_finite() or minimum < 0:
            raise ValueError("Ungültige Menge im historischen Archiv")
        gesamt, abrechenbar, gelesen, ausgeschlossen = summen.get(nummer, (Decimal(0), Decimal(0), 0, 0))
        if gruppenwerte["DataQuality"] in ABRECHENBAR:
            abrechenbar += summe
        else:
            ausgeschlossen += anzahl
        summen[nummer] = (gesamt + summe, abrechenbar, gelesen + anzahl, ausgeschlossen)

    if not summen:
        return []
    datensaetze = []
    for nummer, (punkt, register) in anker.items():
        gesamt, abrechenbar, gelesen, ausgeschlossen = summen.get(nummer, (None, Decimal(0), 0, 0))
        if gelesen > erwartet:
            raise ValueError("Zu viele Messwerte für einen Liefertag")
        datensaetze.append((
            TENANT, datum, punkt, register, nummer, gesamt, abrechenbar, gelesen, erwartet - gelesen, ausgeschlossen,
        ))
    return datensaetze


def importiere_historie(von, bis):
    """Ergänzt Lücken mit serverseitig aggregierten Tageswerten aus dem Roharchiv."""
    url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
    with httpx.Client(timeout=30, headers={"Authorization": f"Bearer {token()}"}) as client, verbinde_tagessummen() as db:
        abfrage = partial(octomesh_abfrage, client, url)
        daten = abfrage(ANKER_ABFRAGE)["runtime"]
        anker = {
            reihe["rtId"]: (einziger_verweis(reihe["parent"]), reihe["obisCode"])
            for reihe in vollstaendige_liste(daten["basicEnergyEnergyMeasurement"])
        }
        if not anker or len(set(anker.values())) != len(anker) or any(not register for _, register in anker.values()):
            raise ValueError("Ungültige Zählpunkt- oder Registerliste")
        db.execute(SCHEMA)
        db.execute(IMPORTSTATUS_SCHEMA)
        bereits_vollstaendig = {
            tag for (tag,) in db.execute(
                """
                SELECT liefertag FROM tagessummen
                WHERE mandant = %s AND liefertag BETWEEN %s AND %s
                GROUP BY liefertag
                HAVING count(*) = %s AND bool_and(fehlend = 0 AND kwh IS NOT NULL)
                """,
                (TENANT, von, bis, len(anker)),
            )
        }
        db.commit()
        for offset in range((bis - von).days + 1):
            datum = von + dt.timedelta(days=offset)
            if datum in bereits_vollstaendig:
                continue
            beginn, ende = tagesfenster(datum)
            variablen = {
                "archiv": ARCHIVE_ID, "anker": list(anker), "von": beginn.isoformat(), "bis": ende.isoformat(),
            }
            daten = abfrage(TAGESSUMMEN_ABFRAGE, variablen)["streamData"]["transientStreamDataQuery"]
            (ergebnis,) = daten["groupingAggregation"]["items"]
            datensaetze = aggregierte_tagessummen(datum, anker, vollstaendige_liste(ergebnis["rows"]))
            if not datensaetze:
                print(f"{datum} · keine archivierten Messwerte", flush=True)
                continue
            gelesen = sum(zeile[7] for zeile in datensaetze)
            fehlend = sum(zeile[8] for zeile in datensaetze)
            with db.transaction():
                db.execute("SELECT pg_advisory_xact_lock(hashtext('eg-aa-tagessummen'))")
                with db.cursor() as cursor:
                    cursor.executemany(
                        UPSERT + " AND (tagessummen.fehlend <> 0 OR tagessummen.kwh IS NULL)", datensaetze,
                    )
                    geaendert = cursor.rowcount
                if geaendert:
                    db.execute(IMPORTSTATUS_SPEICHERN, (TENANT, datum, gelesen, fehlend))
            print(f"{datum} · {len(datensaetze)} Registerreihen · {gelesen} Werte · {fehlend} fehlen", flush=True)


def letzter_abgeschlossener_liefertag(jetzt):
    utc = jetzt.astimezone(dt.timezone.utc)
    return utc.date() - dt.timedelta(days=1 if utc.time() >= IMPORTZEIT_UTC else 2)


def automatischer_zeitraum(jetzt, letzter_import, automatisch_bis):
    bis = letzter_abgeschlossener_liefertag(jetzt)
    if automatisch_bis is not None and automatisch_bis >= bis:
        return None
    von = bis - dt.timedelta(days=KORREKTURTAGE - 1)
    if letzter_import is not None:
        von = min(von, letzter_import + dt.timedelta(days=1))
    return von, bis


def pruefe_automatischen_import():
    with verbinde_tagessummen() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtext('eg-aa-tagessummen'))")
        db.execute(SCHEMA)
        db.execute(IMPORTSTATUS_SCHEMA)
        letzter_import = db.execute(
            "SELECT max(liefertag) FROM tagessummen WHERE mandant = %s", (TENANT,)
        ).fetchone()[0]
        status = db.execute(
            "SELECT automatisch_bis FROM importstatus WHERE mandant = %s", (TENANT,)
        ).fetchone()
    zeitraum = automatischer_zeitraum(
        dt.datetime.now(dt.timezone.utc), letzter_import, status[0] if status else None,
    )
    if zeitraum is not None:
        print(f"Automatischer Import · {zeitraum[0]} bis {zeitraum[1]}", flush=True)
        importiere_zeitraum(*zeitraum, automatisch=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("liefertag", nargs="?", type=dt.date.fromisoformat, help="Liefertag als JJJJ-MM-TT")
    parser.add_argument("--bis", type=dt.date.fromisoformat, help="Letzter Liefertag einschließlich")
    parser.add_argument("--automatisch", action="store_true", help="Täglichen Nachimport als Dienst ausführen")
    parser.add_argument("--historie", action="store_true", help="Fehlende Liefertage per Archivaggregation ergänzen")
    argumente = parser.parse_args()
    datum = argumente.liefertag
    bis = argumente.bis or datum
    if not TENANT:
        parser.error("OCTO_TENANT muss in .env gesetzt sein")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if argumente.automatisch:
        if datum is not None or argumente.bis is not None or argumente.historie:
            parser.error("--automatisch verwendet keine Datumsargumente")
        while True:
            try:
                pruefe_automatischen_import()
            except IMPORT_FEHLER as fehler:
                logging.error("Automatischer Import fehlgeschlagen (%s). Neuer Versuch in fünf Minuten.", type(fehler).__name__)
            time.sleep(300)

    if datum is None or bis < datum or bis == dt.date.max:
        parser.error("Ungültiger Liefertag oder Datumsbereich")
    try:
        if argumente.historie:
            importiere_historie(datum, bis)
        else:
            importiere_zeitraum(datum, bis)
    except IMPORT_FEHLER as fehler:
        parser.exit(1, f"Import fehlgeschlagen ({type(fehler).__name__}). Eingaben und Verbindungen prüfen.\n")


if __name__ == "__main__":
    main()

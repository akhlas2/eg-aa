"""Importiert Wiener Liefertage aus OctoMesh nach lokalem PostgreSQL."""

import argparse
import datetime as dt
import logging
import time
from contextlib import contextmanager
from decimal import Decimal
from functools import partial

import httpx
import psycopg

from data_quality import erwartete_intervalle, pruefe_zeitstempel, tagesintervalle, tagesfenster
from grundabrechnung import (
    ABRECHENBAR,
    STAMMDATEN,
    lade_messreihe,
    messreihen_am_tag,
    octomesh_abfrage,
    summiere_intervalle,
    vollstaendige_liste,
)
from octomesh_client import lade_zeitstempel_mehrerer_anker
from octomesh_oauth import ARCHIVE_ID, ASSETS_URL, TENANT, token
from tagessummen_db import (
    IMPORTLAEUFE_SCHEMA,
    IMPORTLAUF_SPEICHERN,
    IMPORTSTATUS_SCHEMA,
    IMPORTSTATUS_SPEICHERN,
    verbinde_tagessummen,
)
from viertelstunden_db import PilotabgleichFehlgeschlagen, gleiche_tagessummen_ab, speichere_viertelstunden

IMPORT_FEHLER = (httpx.HTTPError, psycopg.Error, RuntimeError, ValueError, TypeError, KeyError, ArithmeticError)
IMPORTZEIT_UTC = dt.time(20, 30)
KORREKTURTAGE = 7
IMPORT_SPERRABFRAGE = "SELECT pg_advisory_xact_lock(hashtext('eg-aa-tagessummen'))"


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


def octomesh_client():
    return httpx.Client(timeout=30, headers={"Authorization": f"Bearer {token()}"})


def lade_messreihen(von, bis, intervalle):
    url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
    with octomesh_client() as client:
        abfrage = partial(octomesh_abfrage, client, url)
        stammdaten = abfrage(STAMMDATEN)["runtime"]
        for punkt, erwartet, register in messreihen_am_tag(stammdaten, intervalle):
            if not erwartet:
                continue
            for code, anker in register.items():
                werte = lade_messreihe(abfrage, ARCHIVE_ID, anker or None, von, bis, intervalle)
                yield punkt["rtId"], code, anker, {ende: wert for ende, wert in werte.items() if ende in erwartet}


def lade_tag(datum):
    url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
    with octomesh_client() as client:
        abfrage = partial(octomesh_abfrage, client, url)
        return tagessummen_am_tag(abfrage, abfrage(STAMMDATEN)["runtime"], datum, pruefe_raster=True)


def schreibe_tagessummen(db, datum, datensaetze, *, historie=False):
    """Ersetzt die Erwartung des Liefertags atomar mit der geprüften Teilnahme."""
    entfernt = db.execute(
        """
        DELETE FROM tagessummen AS alt
        WHERE mandant = %s AND liefertag = %s
          AND NOT EXISTS (
            SELECT 1 FROM unnest(%s::text[], %s::text[]) AS neu(zaehlpunkt, register)
            WHERE neu.zaehlpunkt = alt.zaehlpunkt AND neu.register = alt.register
          )
        """,
        (TENANT, datum, [z[2] for z in datensaetze], [z[3] for z in datensaetze]),
    ).rowcount
    upsert = UPSERT
    if historie:
        upsert += """ AND (
          tagessummen.fehlend <> 0 OR tagessummen.kwh IS NULL
          OR tagessummen.gelesen + tagessummen.fehlend <> EXCLUDED.gelesen + EXCLUDED.fehlend
        )"""
    with db.cursor() as cursor:
        cursor.executemany(upsert, datensaetze)
        return entfernt + cursor.rowcount


@contextmanager
def importtransaktion(db, datum, modus):
    """Protokolliert je Liefertag. Fehler erst nach dem Rollback speichern."""
    beginn = dt.datetime.now(dt.timezone.utc)
    try:
        with db.transaction():
            db.execute(IMPORT_SPERRABFRAGE)
            db.execute(IMPORTLAEUFE_SCHEMA)
            yield beginn
    except IMPORT_FEHLER as fehler:
        if isinstance(fehler, httpx.HTTPError):
            ursache = "OctoMesh-Abruf fehlgeschlagen"
        elif isinstance(fehler, psycopg.Error):
            ursache = "PostgreSQL-Fehler"
        elif isinstance(fehler, PilotabgleichFehlgeschlagen):
            ursache = str(fehler)
        elif isinstance(fehler, RuntimeError):
            ursache = "OctoMesh-Konfiguration oder Antwort prüfen"
        else:
            ursache = "Messdaten oder Registerzuordnung ungültig"
        try:
            with db.transaction():
                db.execute(IMPORT_SPERRABFRAGE)
                db.execute(IMPORTLAEUFE_SCHEMA)
                db.execute(
                    IMPORTLAUF_SPEICHERN, (TENANT, datum, modus, beginn, "fehler", None, None, None, ursache),
                )
        except psycopg.Error:
            logging.error("Importlauf für %s konnte nicht protokolliert werden (%s).", datum, ursache)
        raise


def importiere_zeitraum(von, bis, *, automatisch=False):
    modus = "automatisch" if automatisch else "manuell"
    with verbinde_tagessummen() as db:
        for offset in range((bis - von).days + 1):
            datum = von + dt.timedelta(days=offset)
            with importtransaktion(db, datum, modus) as beginn:
                db.execute(SCHEMA)
                db.execute(IMPORTSTATUS_SCHEMA)
                datensaetze = lade_tag(datum)
                geaendert = schreibe_tagessummen(db, datum, datensaetze)
                gelesen = sum(zeile[7] for zeile in datensaetze)
                fehlend = sum(zeile[8] for zeile in datensaetze)
                db.execute(IMPORTSTATUS_SPEICHERN, (TENANT, datum, gelesen, fehlend))
                db.execute(
                    IMPORTLAUF_SPEICHERN, (TENANT, datum, modus, beginn, "erfolg", gelesen, fehlend, geaendert, None),
                )
                if automatisch and datum == bis:
                    db.execute(
                        "UPDATE importstatus SET automatisch_bis = %s WHERE mandant = %s",
                        (bis, TENANT),
                    )
            print(f"{datum} · {len(datensaetze)} Registerreihen · {gelesen} Werte · {fehlend} fehlen · {geaendert} Zeilen geändert", flush=True)


def importiere_viertelstunden(datum, *, falls_fehlend=False):
    with verbinde_tagessummen() as db, importtransaktion(db, datum, "viertelstunden") as beginn:
        if falls_fehlend and db.execute("SELECT to_regclass('viertelstunden')").fetchone()[0] is not None:
            vorhanden = db.execute(
                "SELECT 1 FROM viertelstunden WHERE mandant = %s AND liefertag = %s LIMIT 1", (TENANT, datum),
            ).fetchone()
            if vorhanden:
                return
        if db.execute("SELECT to_regclass('tagessummen')").fetchone()[0] is None or not db.execute(
            """
            SELECT coalesce(bool_and(fehlend = 0 AND kwh IS NOT NULL), false)
            FROM tagessummen WHERE mandant = %s AND liefertag = %s
            """,
            (TENANT, datum),
        ).fetchone()[0]:
            raise PilotabgleichFehlgeschlagen(
                f"Für den {datum:%d.%m.%Y} sind noch keine vollständigen Tagessummen gespeichert."
            )
        von, bis, intervalle = tagesintervalle(datum)
        reihen = list(lade_messreihen(von, bis, intervalle))
        gelesen = sum(len(werte) for _, _, _, werte in reihen)
        # Die Sollanzahl pro Reihe wird in den Tagessummen gespeichert.
        # Der anschließende Registerabgleich prüft auch Teilnahmetage mit kürzerer Sollzeit.
        if any(not isinstance(qualitaet, str) or not qualitaet.strip()
               for _, _, _, werte in reihen for _, qualitaet in werte.values()):
            raise PilotabgleichFehlgeschlagen(f"Für {datum} fehlen Qualitätskennzeichen.")
        revisionen, geaendert = speichere_viertelstunden(db, TENANT, datum, reihen)
        register, bilanz = gleiche_tagessummen_ab(db, TENANT, datum, ABRECHENBAR)
        db.execute(
            IMPORTLAUF_SPEICHERN,
            (TENANT, datum, "viertelstunden", beginn, "erfolg", gelesen, 0, geaendert, None),
        )
    print(
        f"{datum} · {register} Register geprüft · {gelesen} Viertelstundenwerte · "
        f"{revisionen} neue Einträge · Tagesbilanz {bilanz['netto_kwh']:+.3f} kWh",
        flush=True,
    )


def aggregierte_tagessummen(datum, anker, gruppen, *, leere_reihen=False):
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

    if not summen and not leere_reihen:
        return []
    datensaetze = []
    for nummer, (punkt, register) in anker.items():
        gesamt, abrechenbar, gelesen, ausgeschlossen = summen.get(nummer, (None, Decimal(0), 0, 0))
        if gelesen > erwartet:
            raise ValueError("Zu viele Messwerte für einen Liefertag")
        datensaetze.append((
            TENANT, datum, punkt, register, nummer, gesamt,
            abrechenbar if gelesen > ausgeschlossen else None, gelesen, erwartet - gelesen, ausgeschlossen,
        ))
    return datensaetze


def tagessummen_am_tag(abfrage, stammdaten, datum, *, pruefe_raster=False):
    von, bis, intervalle = tagesintervalle(datum)
    punkte = list(messreihen_am_tag(stammdaten, intervalle))
    if not punkte:
        raise ValueError("Keine Zählpunkt-Stammdaten für den Mandanten")

    volle_reihen = {}
    datensaetze = []
    for punkt, erwartet, register in punkte:
        if not erwartet:
            continue
        punkt_id = punkt["rtId"]
        for code, anker in register.items():
            if anker and erwartet == intervalle:
                volle_reihen[anker] = (punkt_id, code)
                continue
            werte = lade_messreihe(abfrage, ARCHIVE_ID, anker or None, von, bis, intervalle)
            werte = {ende: wert for ende, wert in werte.items() if ende in erwartet}
            qualitaet = summiere_intervalle(erwartet, [werte])
            datensaetze.append((
                TENANT, datum, punkt_id, code, anker,
                sum(menge for menge, _ in werte.values()) if werte else None,
                qualitaet["kwh"], len(werte), qualitaet["fehlend"], qualitaet["ausgeschlossen"],
            ))
    if volle_reihen:
        if pruefe_raster:
            zeitstempel = lade_zeitstempel_mehrerer_anker(abfrage, ARCHIVE_ID, list(volle_reihen), datum)
            for werte in zeitstempel.values():
                pruefung = pruefe_zeitstempel(datum, werte)
                if pruefung["doppelte_zeitstempel"] or pruefung["ungueltige_intervalle"]:
                    raise ValueError("Ungültiges Messintervall im Tagesarchiv")
        variablen = {
            "archiv": ARCHIVE_ID, "anker": list(volle_reihen), "von": von.isoformat(), "bis": bis.isoformat(),
        }
        daten = abfrage(TAGESSUMMEN_ABFRAGE, variablen)["streamData"]["transientStreamDataQuery"]
        ergebnisse = daten["groupingAggregation"]["items"]
        gruppen = vollstaendige_liste(ergebnisse[0]["rows"]) if ergebnisse else []
        datensaetze.extend(aggregierte_tagessummen(datum, volle_reihen, gruppen, leere_reihen=True))
    return datensaetze


def importiere_historie(von, bis):
    """Ergänzt historische Lücken anhand der zum Liefertag aktiven Register."""
    url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
    with octomesh_client() as client, verbinde_tagessummen() as db:
        abfrage = partial(octomesh_abfrage, client, url)
        stammdaten = abfrage(STAMMDATEN)["runtime"]
        db.execute(IMPORT_SPERRABFRAGE)
        db.execute(SCHEMA)
        db.execute(IMPORTSTATUS_SCHEMA)
        vorhandene = {}
        for tag, punkt, code, gelesen, fehlend, menge_vorhanden in db.execute(
            """
            SELECT liefertag, zaehlpunkt, register, gelesen, fehlend, kwh IS NOT NULL
            FROM tagessummen WHERE mandant = %s AND liefertag BETWEEN %s AND %s
            """,
            (TENANT, von, bis),
        ):
            vorhandene.setdefault(tag, {})[punkt, code] = gelesen if menge_vorhanden and not fehlend else None
        db.commit()

        for offset in range((bis - von).days + 1):
            datum = von + dt.timedelta(days=offset)
            _, _, intervalle = tagesintervalle(datum)
            soll = {
                (punkt["rtId"], code): len(erwartet)
                for punkt, erwartet, register in messreihen_am_tag(stammdaten, intervalle)
                if erwartet
                for code in register
            }
            if soll and soll == vorhandene.get(datum):
                continue
            with importtransaktion(db, datum, "historie") as importbeginn:
                datensaetze = tagessummen_am_tag(abfrage, stammdaten, datum)
                geaendert = schreibe_tagessummen(db, datum, datensaetze, historie=True)
                gelesen = sum(zeile[7] for zeile in datensaetze)
                fehlend = sum(zeile[8] for zeile in datensaetze)
                if geaendert:
                    db.execute(IMPORTSTATUS_SPEICHERN, (TENANT, datum, gelesen, fehlend))
                db.execute(
                    IMPORTLAUF_SPEICHERN,
                    (TENANT, datum, "historie", importbeginn, "erfolg" if gelesen else "keine_daten",
                     gelesen, fehlend, geaendert, None),
                )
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
        db.execute(IMPORT_SPERRABFRAGE)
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
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("liefertag", nargs="?", type=dt.date.fromisoformat, help="Liefertag als JJJJ-MM-TT")
    parser.add_argument("--bis", type=dt.date.fromisoformat, help="Letzter Liefertag einschließlich")
    modus = parser.add_mutually_exclusive_group()
    modus.add_argument("--automatisch", action="store_true", help="Täglichen Nachimport als Dienst ausführen")
    modus.add_argument("--historie", action="store_true", help="Fehlende Liefertage per Archivaggregation ergänzen")
    modus.add_argument("--viertelstunden", action="store_true", help="Detailwerte eines Liefertags speichern und abgleichen")
    argumente = parser.parse_args()
    datum = argumente.liefertag
    bis = argumente.bis or datum
    if not TENANT:
        parser.error("OCTO_TENANT muss in .env gesetzt sein")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if argumente.automatisch:
        if datum is not None or argumente.bis is not None:
            parser.error("--automatisch verwendet keine Datumsargumente")
        while True:
            try:
                pruefe_automatischen_import()
            except IMPORT_FEHLER as fehler:
                logging.error("Automatischer Import fehlgeschlagen (%s). Neuer Versuch in fünf Minuten.", type(fehler).__name__)
            time.sleep(300)

    if datum is None or bis < datum or bis == dt.date.max:
        parser.error("Ungültiger Liefertag oder Datumsbereich")
    if argumente.viertelstunden and argumente.bis is not None:
        parser.error("--viertelstunden verwendet genau einen Liefertag")
    try:
        if argumente.viertelstunden:
            importiere_viertelstunden(datum)
        elif argumente.historie:
            importiere_historie(datum, bis)
        else:
            importiere_zeitraum(datum, bis)
    except PilotabgleichFehlgeschlagen as fehler:
        parser.exit(1, f"{fehler}\n")
    except IMPORT_FEHLER as fehler:
        parser.exit(1, f"Import fehlgeschlagen ({type(fehler).__name__}). Eingaben und Verbindungen prüfen.\n")


if __name__ == "__main__":
    main()

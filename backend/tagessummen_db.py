"""Lokaler PostgreSQL-Zugriff für die importierten Tagessummen."""

import datetime as dt
import os
from calendar import monthrange
from decimal import Decimal

import psycopg
from psycopg.rows import dict_row

from grundabrechnung import ANGEBOT, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
from tagesbilanz import berechne_tagesbilanz

GESAMTERZEUGUNG = "1-1:2.9.0 G.01"

IMPORTSTATUS_SCHEMA = """
CREATE TABLE IF NOT EXISTS importstatus (
    mandant text PRIMARY KEY,
    letzter_liefertag date NOT NULL,
    letzter_erfolg timestamptz NOT NULL,
    gelesene_werte integer NOT NULL,
    fehlende_werte integer NOT NULL,
    automatisch_bis date
)
"""

IMPORTSTATUS_SPEICHERN = """
INSERT INTO importstatus
    (mandant, letzter_liefertag, letzter_erfolg, gelesene_werte, fehlende_werte)
VALUES (%s, %s, clock_timestamp(), %s, %s)
ON CONFLICT (mandant) DO UPDATE SET
    letzter_liefertag = EXCLUDED.letzter_liefertag,
    letzter_erfolg = EXCLUDED.letzter_erfolg,
    gelesene_werte = EXCLUDED.gelesene_werte,
    fehlende_werte = EXCLUDED.fehlende_werte
"""

IMPORTLAEUFE_SCHEMA = """
CREATE TABLE IF NOT EXISTS importlaeufe (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mandant text NOT NULL,
    liefertag date NOT NULL,
    modus text NOT NULL,
    beginn timestamptz NOT NULL,
    ende timestamptz NOT NULL DEFAULT clock_timestamp(),
    status text NOT NULL,
    gelesen integer,
    fehlend integer,
    geaendert integer,
    fehler text
);
CREATE INDEX IF NOT EXISTS importlaeufe_mandant_beginn
    ON importlaeufe (mandant, beginn DESC, id DESC)
"""

IMPORTLAUF_SPEICHERN = """
INSERT INTO importlaeufe
    (mandant, liefertag, modus, beginn, status, gelesen, fehlend, geaendert, fehler)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def verbinde_tagessummen():
    passwort = os.getenv("EG_POSTGRES_PASSWORT")
    if not passwort:
        raise RuntimeError("EG_POSTGRES_PASSWORT fehlt")
    return psycopg.connect(
        host=os.getenv("EG_POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("EG_POSTGRES_PORT", "55432"),
        dbname="eg_aa", user="eg_aa",
        password=passwort, connect_timeout=5,
    )


def lade_importstatus(mandant: str) -> dict:
    with verbinde_tagessummen() as db:
        importtabelle, messwerttabelle = db.execute(
            "SELECT to_regclass('importstatus'), to_regclass('tagessummen')"
        ).fetchone()
        daten_bis = (
            db.execute(
                "SELECT max(liefertag) FROM tagessummen WHERE mandant = %s", (mandant,)
            ).fetchone()[0]
            if messwerttabelle else None
        )
        status = (
            db.execute(
                """
                SELECT letzter_liefertag, letzter_erfolg, gelesene_werte,
                       fehlende_werte, automatisch_bis
                FROM importstatus WHERE mandant = %s
                """,
                (mandant,),
            ).fetchone()
            if importtabelle else None
        )
    datenstand = {"daten_bis": daten_bis.isoformat() if daten_bis else None}
    if status is None:
        return {**datenstand, "letzter_erfolg": None}
    tag, erfolg, gelesen, fehlend, auto_bis = status
    return {
        **datenstand,
        "letzter_liefertag": tag.isoformat(),
        "letzter_erfolg": erfolg.isoformat(),
        "gelesene_werte": gelesen,
        "fehlende_werte": fehlend,
        "automatisch_bis": auto_bis.isoformat() if auto_bis else None,
    }


def lade_tagesimport(mandant: str, datum: dt.date) -> str:
    """Liest den Status des Tagesimports ohne einen Viertelstundenabruf einzubeziehen."""
    with verbinde_tagessummen() as db:
        summen, laeufe = db.execute(
            "SELECT to_regclass('tagessummen'), to_regclass('importlaeufe')"
        ).fetchone()
        if laeufe:
            letzter = db.execute(
                """
                SELECT status FROM importlaeufe
                WHERE mandant = %s AND liefertag = %s
                  AND modus IN ('automatisch', 'manuell', 'historie')
                ORDER BY beginn DESC, id DESC LIMIT 1
                """,
                (mandant, datum),
            ).fetchone()
            if letzter == ("fehler",):
                return "importfehler"
        if not summen:
            return "nicht_importiert"
        anzahl, vollstaendig = db.execute(
            """
            SELECT count(*), bool_and(fehlend = 0 AND kwh IS NOT NULL)
            FROM tagessummen WHERE mandant = %s AND liefertag = %s
            """,
            (mandant, datum),
        ).fetchone()
        if not anzahl:
            return "nicht_importiert"
        return "gespeichert" if vollstaendig else "unvollstaendig"


def lade_importlaeufe(mandant: str) -> list[dict]:
    with verbinde_tagessummen() as db, db.cursor(row_factory=dict_row) as cursor:
        if cursor.execute("SELECT to_regclass('importlaeufe') AS tabelle").fetchone()["tabelle"] is None:
            return []
        return cursor.execute(
            """
            SELECT liefertag, modus, beginn, ende, status, gelesen, fehlend, geaendert, fehler
            FROM importlaeufe WHERE mandant = %s
            ORDER BY beginn DESC, id DESC LIMIT 20
            """,
            (mandant,),
        ).fetchall()


def lade_register(mandant: str, von: dt.date, bis: dt.date, *, nur_l1_l2: bool = False) -> list:
    """Im Qualitätsmodus gelten auch ausgeschlossene Intervalle als Lücke."""
    with verbinde_tagessummen() as db:
        return db.execute(
            """
            SELECT liefertag, register, round(sum(menge), 3),
                   sum(luecken), count(menge) = count(*)
            FROM (
                SELECT liefertag, register,
                       CASE WHEN %(nur_l1_l2)s THEN kwh_l1_l2 ELSE kwh END AS menge,
                       fehlend + CASE WHEN %(nur_l1_l2)s THEN ausgeschlossen ELSE 0 END AS luecken
                FROM tagessummen
                WHERE mandant = %(mandant)s AND liefertag BETWEEN %(von)s AND %(bis)s
            ) AS werte
            GROUP BY liefertag, register
            """,
            {"nur_l1_l2": nur_l1_l2, "mandant": mandant, "von": von, "bis": bis},
        ).fetchall()


def register_pro_tag(zeilen) -> dict:
    register_je_tag = {}
    for datum, register, kwh, fehlend, alle_mengen_vorhanden in zeilen:
        register_je_tag.setdefault(datum, {})[register] = {
            "kwh": kwh,
            "vollstaendig": all((kwh is not None, fehlend == 0, alle_mengen_vorhanden)),
        }
    return register_je_tag


def register_vollstaendig(register: dict, benoetigt: set[str]) -> bool:
    return benoetigt <= register.keys() and all(register[code]["vollstaendig"] for code in benoetigt)


def verlaufsgrenzen(mandant: str, bis: dt.date, anzahl_tage: int | None) -> tuple[dt.date | None, dt.date | None]:
    if anzahl_tage is not None:
        return bis - dt.timedelta(days=anzahl_tage - 1), bis
    with verbinde_tagessummen() as db:
        return db.execute(
            "SELECT min(liefertag), max(liefertag) FROM tagessummen WHERE mandant = %s AND liefertag <= %s",
            (mandant, bis),
        ).fetchone()


def lade_nettoverlauf(mandant: str, bis: dt.date, anzahl_tage: int | None = 30) -> dict:
    von, bis = verlaufsgrenzen(mandant, bis, anzahl_tage)
    if von is None:
        return {"tage": []}
    if anzahl_tage is None:
        anzahl_tage = (bis - von).days + 1
    return nettoverlauf_aus_registern(mandant, von, lade_register(mandant, von, bis), anzahl_tage)


def lade_ist_vergleich(mandant: str, datum: dt.date, referenz_kwh: Decimal) -> dict:
    """Vergleicht einen Netto-Referenzwert mit der vollständigen Ist-Bilanz desselben Liefertags."""
    (tag,) = lade_nettoverlauf(mandant, datum, 1)["tage"]
    if tag["status"] != "vollstaendig":
        return {"status": tag["status"]}

    ist_kwh = Decimal(str(tag["netto_kwh"]))
    differenz = ist_kwh - referenz_kwh
    return {
        "status": "vollstaendig",
        "ist_kwh": float(ist_kwh),
        "ist_position": tag["position"],
        "differenz_kwh": float(differenz),
        "absolute_abweichung_kwh": float(abs(differenz)),
    }


def nettoverlauf_aus_registern(mandant: str, von: dt.date, zeilen, anzahl_tage: int = 30) -> dict:
    """Unterscheidet Importlücken von Messlücken im gewählten Kalenderraster."""
    register_je_tag = register_pro_tag(zeilen)
    benoetigt = {GESAMTVERBRAUCH, VERBRAUCH, ANGEBOT, UEBERSCHUSS}
    tage = []
    for offset in range(anzahl_tage):
        datum = von + dt.timedelta(days=offset)
        register = register_je_tag.get(datum)
        tag = {"datum": datum.isoformat(), "status": "nicht_importiert", "netto_kwh": None}
        if register is not None:
            tag["status"] = "unvollstaendig"
            if register_vollstaendig(register, benoetigt):
                bilanz = berechne_tagesbilanz({
                    "mandant": mandant,
                    "tage": [{"datum": tag["datum"], "register": register}],
                })
                tag.update(netto_kwh=bilanz["netto_kwh"], status="vollstaendig", position=bilanz["position"])
        tage.append(tag)
    return {"tage": tage}


def lade_monatsprofil(mandant: str, bis: dt.date, zeitraum: str | None = None) -> dict:
    stichtag = bis
    if zeitraum is None:
        monat_index = max(0, (bis.year - 1) * 12 + bis.month - 1 - 11)
        jahr, monat = divmod(monat_index, 12)
        von = dt.date(jahr + 1, monat + 1, 1)
    else:
        von, bis = verlaufsgrenzen(mandant, bis, None if zeitraum == "alle" else int(zeitraum))
    monate = monatsprofil_aus_registern(lade_register(mandant, von, bis)) if von else []
    verbrauch = sum(monat["verbrauch_kwh"] or 0 for monat in monate)
    deckung = sum(monat["eigendeckung_kwh"] or 0 for monat in monate)
    angebot = sum(monat["eingebracht_kwh"] or 0 for monat in monate)
    ueberschuss = sum(monat["ueberschuss_kwh"] or 0 for monat in monate)
    return {
        "von": von.isoformat() if von else None,
        "bis": (bis or stichtag).isoformat(),
        "monate": monate,
        "kennzahlen": {
            "tage_vollstaendig": sum(monat["tage_vollstaendig"] for monat in monate),
            "deckungsgrad_prozent": 100 * deckung / verbrauch if verbrauch else None,
            "ueberschussquote_prozent": 100 * ueberschuss / angebot if angebot else None,
        },
    }


def monatsprofil_aus_registern(zeilen) -> list[dict]:
    """Summiert gemeinsame, vollständige Datentage je Kalendermonat."""
    benoetigt = {GESAMTVERBRAUCH, GESAMTERZEUGUNG, VERBRAUCH, ANGEBOT, UEBERSCHUSS}
    gruppen = {}
    for datum, register in register_pro_tag(zeilen).items():
        monat = datum.replace(day=1)
        gruppe = gruppen.setdefault(
            monat, {"tage_importiert": 0, "tage_vollstaendig": 0, "summen": dict.fromkeys(benoetigt, Decimal(0))}
        )
        gruppe["tage_importiert"] += 1
        if register_vollstaendig(register, benoetigt):
            gruppe["tage_vollstaendig"] += 1
            for code in benoetigt:
                gruppe["summen"][code] += register[code]["kwh"]

    monate = []
    for monat, gruppe in sorted(gruppen.items()):
        voll = gruppe["tage_vollstaendig"]
        summen = gruppe["summen"]
        verbrauch = summen[GESAMTVERBRAUCH]
        deckung = summen[VERBRAUCH]
        angebot = summen[ANGEBOT]
        monate.append({
            "monat": monat.isoformat(),
            "tage_kalender": monthrange(monat.year, monat.month)[1],
            "tage_importiert": gruppe["tage_importiert"],
            "tage_vollstaendig": voll,
            "verbrauch_kwh": verbrauch if voll else None,
            "erzeugung_kwh": summen[GESAMTERZEUGUNG] if voll else None,
            "eigendeckung_kwh": deckung if voll else None,
            "eingebracht_kwh": angebot if voll else None,
            "ueberschuss_kwh": summen[UEBERSCHUSS] if voll else None,
            "deckungsgrad_prozent": 100 * deckung / verbrauch if verbrauch else None,
            "ueberschussquote_prozent": 100 * summen[UEBERSCHUSS] / angebot if angebot else None,
        })
    return monate

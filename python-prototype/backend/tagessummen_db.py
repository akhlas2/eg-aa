"""Lokaler PostgreSQL-Zugriff für die importierten Tagessummen."""

import datetime as dt
import os
from calendar import monthrange
from decimal import Decimal

import psycopg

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
        vorhanden = db.execute("SELECT to_regclass('importstatus')").fetchone()[0]
        status = (
            db.execute(
                """
                SELECT letzter_liefertag, letzter_erfolg, gelesene_werte,
                       fehlende_werte, automatisch_bis
                FROM importstatus WHERE mandant = %s
                """,
                (mandant,),
            ).fetchone()
            if vorhanden else None
        )
    if status is None:
        return {"letzter_erfolg": None}
    tag, erfolg, gelesen, fehlend, auto_bis = status
    return {
        "letzter_liefertag": tag.isoformat(),
        "letzter_erfolg": erfolg.isoformat(),
        "gelesene_werte": gelesen,
        "fehlende_werte": fehlend,
        "automatisch_bis": auto_bis.isoformat() if auto_bis else None,
    }


def lade_register(mandant: str, von: dt.date, bis: dt.date) -> list:
    with verbinde_tagessummen() as db:
        return db.execute(
            """
            SELECT liefertag, register, round(sum(kwh), 3),
                   sum(fehlend), count(kwh) = count(*)
            FROM tagessummen
            WHERE mandant = %s AND liefertag BETWEEN %s AND %s
            GROUP BY liefertag, register
            """,
            (mandant, von, bis),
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


def lade_nettoverlauf(mandant: str, bis: dt.date) -> dict:
    von = bis - dt.timedelta(days=29)
    return nettoverlauf_aus_registern(mandant, von, lade_register(mandant, von, bis))


def nettoverlauf_aus_registern(mandant: str, von: dt.date, zeilen) -> dict:
    """Unterscheidet Importlücken von Messlücken im 30-Tage-Raster."""
    register_je_tag = register_pro_tag(zeilen)
    benoetigt = {GESAMTVERBRAUCH, VERBRAUCH, ANGEBOT, UEBERSCHUSS}
    tage = []
    for offset in range(30):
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


def lade_monatsprofil(mandant: str, bis: dt.date) -> dict:
    monat_index = max(0, (bis.year - 1) * 12 + bis.month - 1 - 11)
    jahr, monat = divmod(monat_index, 12)
    von = dt.date(jahr + 1, monat + 1, 1)
    return {"bis": bis.isoformat(), "monate": monatsprofil_aus_registern(lade_register(mandant, von, bis))}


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
            "deckungsgrad_prozent": 100 * deckung / verbrauch if verbrauch else None,
            "ueberschussquote_prozent": 100 * summen[UEBERSCHUSS] / angebot if angebot else None,
        })
    return monate

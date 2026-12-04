"""Versionierte OctoMesh-Viertelstunden und Abgleich mit den Tagessummen."""

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP

from data_quality import tagesfenster
from grundabrechnung import GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH
from tagessummen_db import GESAMTERZEUGUNG, verbinde_tagessummen
from tagesbilanz import berechne_tagesbilanz

SCHEMA = """
CREATE TABLE IF NOT EXISTS viertelstunden (
    mandant text NOT NULL,
    liefertag date NOT NULL,
    zaehlpunkt text NOT NULL,
    register text NOT NULL,
    intervall_ende timestamptz NOT NULL,
    revision integer NOT NULL,
    anker text NOT NULL,
    kwh numeric NOT NULL,
    qualitaet text NOT NULL,
    PRIMARY KEY (mandant, liefertag, zaehlpunkt, register, intervall_ende, revision)
)
"""

NEUESTE_MESSWERTE = """
SELECT DISTINCT ON (zaehlpunkt, register, intervall_ende)
    zaehlpunkt, register, intervall_ende, revision, anker, kwh, qualitaet
FROM viertelstunden
WHERE mandant = %s AND liefertag = %s
ORDER BY zaehlpunkt, register, intervall_ende, revision DESC
"""

INSERT_MESSWERT = """
INSERT INTO viertelstunden
    (mandant, liefertag, zaehlpunkt, register, intervall_ende, revision, anker, kwh, qualitaet)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

PROFILREGISTER = {
    GESAMTVERBRAUCH: "verbrauch_kwh",
    GESAMTERZEUGUNG: "erzeugung_kwh",
    VERBRAUCH: "eigendeckung_kwh",
    UEBERSCHUSS: "ueberschuss_kwh",
}
SUMMEN_TOLERANZ_KWH = Decimal("0.000000001")


def lade_tagesprofil(mandant: str, datum: dt.date | None) -> dict:
    with verbinde_tagessummen() as db:
        if db.execute("SELECT to_regclass('viertelstunden')").fetchone()[0] is None:
            return {"datum": datum, "intervalle": []}
        if datum is None:
            datum = db.execute(
                "SELECT max(liefertag) FROM viertelstunden WHERE mandant = %s", (mandant,),
            ).fetchone()[0]
        if datum is None:
            return {"datum": None, "intervalle": []}
        zeilen = db.execute(
            f"""
            WITH aktuell AS ({NEUESTE_MESSWERTE}),
                 reihen AS (
                     SELECT register, count(DISTINCT zaehlpunkt) AS erwartet
                     FROM aktuell GROUP BY register
                 )
            SELECT intervall_ende, register,
                   CASE WHEN count(*) = erwartet THEN sum(kwh) END
            FROM aktuell JOIN reihen USING (register)
            WHERE register = ANY(%s)
            GROUP BY intervall_ende, register, erwartet
            """,
            (mandant, datum, list(PROFILREGISTER)),
        ).fetchall()
    return {"datum": datum, "intervalle": tagesprofil_aus_registern(datum, zeilen)}


def tagesprofil_aus_registern(datum, zeilen):
    if not zeilen:
        return []
    summen = {(ende, register): kwh for ende, register, kwh in zeilen}
    beginn, ende = tagesfenster(datum)
    schritt = dt.timedelta(minutes=15)
    profil = []
    while beginn < ende:
        intervall_ende = beginn + schritt
        punkt = {"beginn": beginn.isoformat()}
        for register, feld in PROFILREGISTER.items():
            menge = summen.get((intervall_ende, register))
            punkt[feld] = float(menge) if menge is not None else None
        profil.append(punkt)
        beginn = intervall_ende
    return profil


class PilotabgleichFehlgeschlagen(ValueError):
    """Der Liefertag erfüllt die Bedingungen für einen geprüften Detailimport nicht."""


def speichere_viertelstunden(db, mandant, datum, messreihen):
    db.execute(SCHEMA)
    vorhanden = {
        (punkt, register, ende): (revision, anker, kwh, qualitaet)
        for punkt, register, ende, revision, anker, kwh, qualitaet
        in db.execute(NEUESTE_MESSWERTE, (mandant, datum))
    }
    eintraege = []
    for punkt, register, anker, werte in messreihen:
        for ende, (kwh, qualitaet) in werte.items():
            gespeichert = vorhanden.get((punkt, register, ende))
            if gespeichert is not None and gespeichert[1:] == (anker, kwh, qualitaet):
                continue
            revision = 1 if gespeichert is None else gespeichert[0] + 1
            eintraege.append((mandant, datum, punkt, register, ende, revision, anker, kwh, qualitaet))
    with db.cursor() as cursor:
        cursor.executemany(INSERT_MESSWERT, eintraege)
    geaenderte_register = len({eintrag[2:4] for eintrag in eintraege})
    return len(eintraege), geaenderte_register


def registersummen_stimmen(referenz, rohwerte):
    """Archivaggregation kann im letzten Stellenbereich von Dezimalsummen abweichen."""
    if referenz is None or rohwerte is None or referenz[2:] != rohwerte[2:]:
        return False
    return all(
        alt == neu or (alt is not None and neu is not None and abs(alt - neu) <= SUMMEN_TOLERANZ_KWH)
        for alt, neu in zip(referenz[:2], rohwerte[:2])
    )


def gleiche_tagessummen_ab(db, mandant, datum, abrechenbare_qualitaeten):
    referenz = {
        zeile[:3]: zeile[3:]
        for zeile in db.execute(
            """
            SELECT zaehlpunkt, register, anker, kwh, kwh_l1_l2, gelesen, ausgeschlossen, fehlend
            FROM tagessummen WHERE mandant = %s AND liefertag = %s
            """,
            (mandant, datum),
        )
    }
    rohwerte = {
        zeile[:3]: zeile[3:]
        for zeile in db.execute(
            f"""
            WITH aktuell AS ({NEUESTE_MESSWERTE})
            SELECT zaehlpunkt, register, anker, sum(kwh),
                   sum(kwh) FILTER (WHERE qualitaet = ANY(%s)), count(*),
                   count(*) FILTER (WHERE NOT (qualitaet = ANY(%s))), 0
            FROM aktuell GROUP BY zaehlpunkt, register, anker
            """,
            (mandant, datum, sorted(abrechenbare_qualitaeten), sorted(abrechenbare_qualitaeten)),
        )
    }
    abweichungen = sum(
        not registersummen_stimmen(referenz.get(code), rohwerte.get(code))
        for code in referenz.keys() | rohwerte.keys()
    )
    if not referenz or abweichungen:
        raise PilotabgleichFehlgeschlagen(
            f"Abgleich für {datum} fehlgeschlagen: {abweichungen} abweichende Registerzeilen. "
            "Die vorhandenen Tagessummen prüfen."
        )

    summen = {}
    for (_, register, _), (kwh, *_) in rohwerte.items():
        summen[register] = summen.get(register, Decimal(0)) + kwh
    bilanz = berechne_tagesbilanz({
        "mandant": mandant,
        "tage": [{
            "datum": datum.isoformat(),
            "register": {
                register: {"kwh": kwh.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)}
                for register, kwh in summen.items()
            },
        }],
    })
    return len(rohwerte), bilanz

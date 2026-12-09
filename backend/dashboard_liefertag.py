"""Zeitplan und vorläufige Messwerte für die historische Dashboard-Ansicht."""
import datetime as dt
from decimal import Decimal

from data_quality import ZEITZONE
from grundabrechnung import GESAMTERZEUGUNG, GESAMTVERBRAUCH
from import_tagessummen import IMPORTZEIT_UTC
from tagesbilanz import VERTEILUNGSREGISTER

SIMULATIONSZEIT_UTC = dt.time(4, 30)
VERTEILUNGSZEIT_UTC = dt.time(20)


def termine(datum: dt.date) -> dict[str, dt.datetime]:
    folgetag = datum + dt.timedelta(days=1)
    return {
        name: dt.datetime.combine(folgetag, uhrzeit, dt.timezone.utc).astimezone(ZEITZONE)
        for name, uhrzeit in (
            ("rohdaten", SIMULATIONSZEIT_UTC), ("verteilung", VERTEILUNGSZEIT_UTC), ("import", IMPORTZEIT_UTC)
        )
    }


def beobachtete_rohmengen(zeilen):
    """Summiert vorhandene L1/L2-Rohwerte und weist das Intervallsoll je Richtung aus."""
    ergebnis = {}
    for richtung, code in (("verbrauch", GESAMTVERBRAUCH), ("erzeugung", GESAMTERZEUGUNG)):
        reihen = [r for r in zeilen if r[3] == code]
        gemessen = sum(r[7] - r[9] for r in reihen)
        ergebnis[richtung] = {
            "kwh": sum((r[6] for r in reihen if r[6] is not None), Decimal(0)) if gemessen else None,
            "werte": gemessen,
            "erwartet": sum(r[7] + r[8] for r in reihen),
        }
    return ergebnis


def quellenstatus(qualitaet, bilanz, daten, geplant, jetzt):
    if bilanz is not None:
        return "vollstaendig"
    if qualitaet["zusammenfassung"]["fehler"]:
        return "abruffehler"
    if not qualitaet["anzahl_anker"]:
        return "keine_teilnahme"
    hat_rohdaten = any(r[7] for r in daten if r[3] in (GESAMTVERBRAUCH, GESAMTERZEUGUNG))
    if daten and not hat_rohdaten:
        return "rohdaten_fehlen"
    verteilung = [r for r in daten if r[3] in VERTEILUNGSREGISTER]
    if hat_rohdaten and verteilung and not any(r[7] for r in verteilung):
        return "verteilung_ausstehend" if jetzt < geplant["verteilung"] else "verteilung_fehlt"
    return "unvollstaendig"

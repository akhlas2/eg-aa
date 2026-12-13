"""Persönliche Monat- und Jahresvorschau aus den importierten EG-Tagessummen."""
import datetime as dt
from calendar import monthrange
from decimal import Decimal
from itertools import groupby

from data_quality import VIERTELSTUNDE, tagesfenster
from grundabrechnung import (
    ANGEBOT, GESAMTERZEUGUNG, GESAMTVERBRAUCH, UEBERSCHUSS, VERBRAUCH,
    berechne_euro_vorschau, einziger_verweis, messreihen_am_tag, teilnahmeintervalle,
    vollstaendige_liste,
)
from import_tagessummen import letzter_abgeschlossener_liefertag
from tagessummen_db import verbinde_tagessummen

SEITEN = ("verbrauch", "erzeugung")


def lade_eigene_register(mandant, punkte, von, bis):
    if not punkte:
        return {}
    with verbinde_tagessummen() as db:
        db.execute("SET TRANSACTION READ ONLY")
        zeilen = db.execute("""
            SELECT liefertag, zaehlpunkt, register, anker, gelesen, kwh_l1_l2
            FROM tagessummen
            WHERE mandant = %s AND zaehlpunkt = ANY(%s) AND liefertag BETWEEN %s AND %s
              AND fehlend = 0 AND ausgeschlossen = 0 AND kwh_l1_l2 IS NOT NULL
        """, (mandant, list(punkte), von, bis)).fetchall()
    return {(tag, punkt, code, anker, anzahl): menge
            for tag, punkt, code, anker, anzahl, menge in zeilen}


def summe(werte):
    return sum(werte, Decimal(0)) if werte and None not in werte else None


def kundentag(tag, punkte, register):
    von, bis = tagesfenster(tag)
    intervalle = {von + i * VIERTELSTUNDE for i in range(1, (bis - von) // VIERTELSTUNDE + 1)}
    mengen = {feld: [] for feld in ("verbrauch", "erzeugung", "gesamtverbrauch", "gesamterzeugung")}
    for kennung, (punkt, anker) in punkte.items():
        anzahl = len(teilnahmeintervalle(punkt, intervalle, VIERTELSTUNDE))
        if not anzahl:
            continue

        def wert(code):
            if not anker.get(code):
                return None
            return register.get((tag, kennung, code, anker[code], anzahl))

        if GESAMTERZEUGUNG in anker:
            mengen["gesamterzeugung"].append(wert(GESAMTERZEUGUNG))
            angebot, rest = wert(ANGEBOT), wert(UEBERSCHUSS)
            verteilt = angebot - rest if None not in (angebot, rest) and angebot >= rest else None
            mengen["erzeugung"].append(verteilt)
        else:
            mengen["gesamtverbrauch"].append(wert(GESAMTVERBRAUCH))
            mengen["verbrauch"].append(wert(VERBRAUCH))
    return {
        "datum": tag,
        "aktiv": [seite for seite in SEITEN if mengen[seite]],
        **{feld + "_kwh": summe(werte) for feld, werte in mengen.items()},
    }


def zusammenfassung(tage):
    """Geldbeträge je Liefertag runden. Fehlende Werte nie als Null verrechnen."""
    ergebnis = {"teilnahmetage": sum(bool(t["aktiv"]) for t in tage)}
    saldo = []
    for seite in SEITEN:
        aktiv = [t for t in tage if seite in t["aktiv"]]
        for feld in ("gesamt" + seite + "_kwh", seite + "_kwh", seite + "_eur"):
            ergebnis[feld] = summe([t[feld] for t in aktiv])
        if aktiv:
            betrag = ergebnis[seite + "_eur"]
            saldo.append(-betrag if seite == "erzeugung" and betrag is not None else betrag)
    ergebnis["saldo_eur"] = summe(saldo)
    ergebnis["lueckentage"] = sum(
        any(t[seite + "_kwh"] is None or t["gesamt" + seite + "_kwh"] is None for seite in t["aktiv"])
        for t in tage
    )
    return ergebnis


def eigener_zeitraum(datum, zeitraum, mandant, daten, anlagen, jetzt):
    monat = zeitraum == "monat"
    von = datum.replace(day=1, month=datum.month if monat else 1)
    ende = datum.replace(day=monthrange(datum.year, datum.month)[1]) if monat else dt.date(datum.year, 12, 31)
    bis = min(ende, letzter_abgeschlossener_liefertag(jetzt))
    punkte = {}
    # Erst die Zuordnung prüfen. Die Teilnahme wird pro Liefertag ausgewertet.
    for punkt, _, anker in messreihen_am_tag(daten, set()):
        if einziger_verweis(punkt["parent"]) in anlagen:
            if punkt["rtId"] in punkte:
                raise ValueError("Mehrdeutige Zählpunktzuordnung")
            punkte[punkt["rtId"]] = (punkt, anker)
    register = lade_eigene_register(mandant, punkte, von, bis) if bis >= von else {}
    tage = [kundentag(von + dt.timedelta(days=i), punkte, register) for i in range((bis - von).days + 1)]
    preise = vollstaendige_liste(daten["energyCommunityEnergyPrice"])
    vorschau = berechne_euro_vorschau(tage, preise)
    gruppen = groupby(tage, key=lambda t: t["datum"] if monat else t["datum"].replace(day=1))
    return {
        "von": von, "bis": bis if tage else None, "zeitraum": zeitraum, "laufend": bis < ende,
        "tarife_eur_pro_kwh": vorschau["tarife_eur_pro_kwh"],
        "zeilen": [{"datum": start, **zusammenfassung(list(gruppe))} for start, gruppe in gruppen],
        **zusammenfassung(tage),
    }

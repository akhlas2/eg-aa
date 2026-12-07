
"""Datenqualitätsprüfung für alle Messdaten-Anker der EG."""

import datetime as dt

from functools import partial

import httpx

from data_quality import pruefe_zeitstempel, tagesintervalle
from grundabrechnung import STAMMDATEN, messreihen_am_tag, octomesh_abfrage
from octomesh_client import lade_zeitstempel_mehrerer_anker
from octomesh_oauth import ARCHIVE_ID, ASSETS_URL, TENANT, token


def pruefe_eg_zeitraumtag(abfrage, archiv, anker_ids, datum: dt.date) -> dict:
    zeitstempel = lade_zeitstempel_mehrerer_anker(abfrage, archiv, anker_ids, datum)
    pruefungen = [pruefe_zeitstempel(datum, werte) for werte in zeitstempel.values()]
    vollstaendig = sum(pruefung["vollstaendig"] for pruefung in pruefungen)
    return {
        "datum": datum.isoformat(),
        "messreihen": len(pruefungen),
        "vollstaendig": vollstaendig,
        "unvollstaendig": len(pruefungen) - vollstaendig,
        "fehlende_intervalle": sum(pruefung["fehlende_intervalle"] for pruefung in pruefungen),
        "doppelte_zeitstempel": sum(pruefung["doppelte_zeitstempel"] for pruefung in pruefungen),
        "ungueltige_intervalle": sum(pruefung["ungueltige_intervalle"] for pruefung in pruefungen),
    }


def pruefe_stammdaten_tag(abfrage, archiv, stammdaten, datum):
    _, _, intervalle = tagesintervalle(datum)
    punkte = list(messreihen_am_tag(stammdaten, intervalle))
    anker_ids = [anker for _, erwartet, register in punkte if erwartet for anker in register.values() if anker]
    zeitstempel = lade_zeitstempel_mehrerer_anker(abfrage, archiv, anker_ids, datum) if anker_ids else {}
    ergebnisse = []
    zaehlpunkte = []
    for punkt, erwartet, register in punkte:
        befund = {
            "zaehlpunkt": punkt["name"],
            "zaehlpunktnummer": punkt["meteringPointNumber"],
        }
        zeilen = []
        if erwartet:
            for obis, anker in register.items():
                werte = zeitstempel.get(anker, [])
                pruefung = pruefe_zeitstempel(datum, werte, erwartet)
                status = (
                    "keine_messreihe" if not anker else
                    "keine_messwerte" if not pruefung["vorhandene_werte"] else
                    "vollstaendig" if pruefung["vollstaendig"] else "unvollstaendig"
                )
                zeilen.append({
                    **befund, "anker_id": anker or None, "obis_code": obis,
                    "status": status, "datenqualitaet": pruefung,
                })
        vollstaendig = sum(zeile["status"] == "vollstaendig" for zeile in zeilen)
        status = (
            "keine_teilnahme" if not erwartet else
            "keine_messreihe" if not any(register.values()) else
            "keine_messwerte" if not any(z["datenqualitaet"]["vorhandene_werte"] for z in zeilen) else
            "vollstaendig" if vollstaendig == len(zeilen) else "unvollstaendig"
        )
        zaehlpunkte.append({**befund, "status": status, "vollstaendig": vollstaendig, "gesamt": len(zeilen)})
        ergebnisse.extend(zeilen)
    vollstaendig = sum(z["status"] == "vollstaendig" for z in ergebnisse)
    return {
        "datum": datum.isoformat(),
        "anzahl_zaehlpunkte": sum(bool(erwartet) for _, erwartet, _ in punkte),
        "anzahl_anker": len(ergebnisse),
        "zusammenfassung": {
            "vollstaendig": vollstaendig,
            "unvollstaendig": len(ergebnisse) - vollstaendig,
            "fehler": 0,
        },
        "ergebnisse": ergebnisse,
        "zaehlpunkte": zaehlpunkte,
    }


def pruefe_eg_datenqualitaet(datum: dt.date) -> dict:
    url = f"{ASSETS_URL}/tenants/{TENANT}/GraphQL"
    with httpx.Client(timeout=30, headers={"Authorization": f"Bearer {token()}"}) as client:
        abfrage = partial(octomesh_abfrage, client, url)
        return pruefe_stammdaten_tag(abfrage, ARCHIVE_ID, abfrage(STAMMDATEN)["runtime"], datum)

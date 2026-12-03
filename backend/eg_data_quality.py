
"""Datenqualitätsprüfung für alle Messdaten-Anker der EG."""

import datetime as dt

from octomesh_client import (
    lade_messdaten_anker,
    lade_zeitstempel,
    lade_zeitstempel_mehrerer_anker,
)
from data_quality import pruefe_zeitstempel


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


def pruefe_eg_datenqualitaet(datum: dt.date) -> dict:
    """Prüft alle Messdaten-Anker für einen bestimmten Tag."""

    anker_liste = lade_messdaten_anker()

    ergebnisse = []
    vollstaendig = 0
    unvollstaendig = 0
    fehler = 0

    for anker in anker_liste:
        parent = anker["parent"]["items"][0]

        eintrag = {
            "zaehlpunkt": parent["name"],
            "zaehlpunktnummer": parent["meteringPointNumber"],
            "anker_id": anker["rtId"],
            "obis_code": anker["obisCode"],
        }

        try:
            zeitstempel = lade_zeitstempel(
                datum,
                anker["rtId"],
            )

            pruefung = pruefe_zeitstempel(
                datum,
                zeitstempel,
            )

            eintrag["datenqualitaet"] = pruefung

            if pruefung["vollstaendig"]:
                vollstaendig += 1
                eintrag["status"] = "vollstaendig"
            else:
                unvollstaendig += 1
                eintrag["status"] = "unvollstaendig"

        except Exception:
            fehler += 1
            eintrag["status"] = "fehler"
            eintrag["datenqualitaet"] = None

        ergebnisse.append(eintrag)

    return {
        "datum": datum.isoformat(),
        "anzahl_zaehlpunkte": len({
            a["parent"]["items"][0]["rtId"]
            for a in anker_liste
        }),
        "anzahl_anker": len(anker_liste),
        "zusammenfassung": {
            "vollstaendig": vollstaendig,
            "unvollstaendig": unvollstaendig,
            "fehler": fehler,
        },
        "ergebnisse": ergebnisse,
    }

"""Meldeablauf für den simulierten EG-AA-Speicher in Labor 4b."""

import argparse
import datetime as dt
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

from data_quality import ZEITZONE, tagesfenster

MANDANT = "eg-aa"
ADAPTER_HOST = "adapter-eg-aa.machasing.com"
SCHRITT = dt.timedelta(minutes=15)


class Meldefehler(RuntimeError):
    """Der technische Zugang oder die Verarbeitung der Meldung ist fehlgeschlagen."""


def pruefe_zaehlernummern(ladepunkt, entladepunkt):
    nummern = (ladepunkt, entladepunkt)
    if len(set(nummern)) != 2 or not all(re.fullmatch(r"AT009998[0-9]{25}", nr) for nr in nummern):
        raise ValueError("Zwei verschiedene 33-stellige Zählpunktnummern aus AT009998… angeben.")


def speicherplan(datum, ladepunkt, entladepunkt):
    """Erstellt zwei Zählpunkte und vollständige Intervalle eines Wiener Kalendertags."""
    pruefe_zaehlernummern(ladepunkt, entladepunkt)
    beginn, ende = tagesfenster(datum)
    zaehlpunkte = []
    messreihen = []
    for nummer, richtung, name, meldezeit, menge in (
        (ladepunkt, "consumption", "Speicher lädt", dt.time(12), 1.0),
        (entladepunkt, "production", "Speicher entlädt", dt.time(18), 0.8),
    ):
        identitaet = {"meteringPointNumber": nummer, "direction": richtung}
        zaehlpunkte.append({
            **identitaet, "displayName": f"EG-AA {name}", "participationFrom": datum.isoformat(),
            "participationFactor": 100,
        })
        meldebeginn = dt.datetime.combine(datum, meldezeit, ZEITZONE).astimezone(dt.timezone.utc)
        werte = []
        zeit = beginn
        while zeit < ende:
            bis = zeit + SCHRITT
            werte.append({
                "from": zeit.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": bis.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "kWh": menge if zeit == meldebeginn else 0,
            })
            zeit = bis
        messreihen.append({**identitaet, "values": werte})
    return zaehlpunkte, {"readings": messreihen}


class MeterReporter:
    def __init__(self, http, adapter_url, token_url, client_id, client_secret):
        adapter = urlsplit(adapter_url)
        token = urlsplit(token_url)
        if (
            adapter.scheme != "https" or adapter.netloc != ADAPTER_HOST
            or adapter.path.rstrip("/") != f"/{MANDANT}" or adapter.query or adapter.fragment
        ):
            raise Meldefehler(f"Adapter-Adresse für {MANDANT} auf https://{ADAPTER_HOST}/{MANDANT} prüfen.")
        if token.scheme != "https" or not token.hostname or token.username or token.password:
            raise Meldefehler("Die bestätigte HTTPS-Token-Adresse fehlt oder ist ungültig.")
        if not client_id or not client_secret:
            raise Meldefehler("Client-ID und Client-Secret für MeterReporter fehlen.")

        self.http = http
        self.adapter_url = adapter_url.rstrip("/")
        antwort = self._post(token_url, "Tokenabruf", data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "octo_api",
            "acr_values": f"tenant:{MANDANT}",
        })
        zugriffstoken = antwort.get("access_token")
        if not isinstance(zugriffstoken, str) or not zugriffstoken:
            raise Meldefehler("Die Token-Antwort enthält kein Zugriffstoken.")
        self.headers = {"Authorization": f"Bearer {zugriffstoken}"}

    def _post(self, url, aktion, **kwargs):
        try:
            antwort = self.http.post(url, **kwargs)
            antwort.raise_for_status()
            payload = antwort.json()
        except httpx.HTTPStatusError as fehler:
            raise Meldefehler(f"{aktion} abgewiesen (HTTP {fehler.response.status_code}).") from None
        except (httpx.RequestError, ValueError):
            raise Meldefehler(f"{aktion} fehlgeschlagen oder Antwort ungültig.") from None
        if not isinstance(payload, dict):
            raise Meldefehler(f"{aktion} liefert keine Objekt-Antwort.")
        return payload

    def adapter_aufrufen(self, route, daten):
        antwort = self._post(f"{self.adapter_url}/{route}", route, headers=self.headers, json=daten)
        status = antwort.get("status")
        if status != "ok":
            hinweis = ""
            if "DAY_FROZEN" in json.dumps(antwort):
                hinweis = " Der Liefertag ist nach dem Meldeschluss eingefroren."
            elif status == "partial":
                hinweis = " Der Adapter hat nur einen Teil übernommen. Vor der Wiederholung den Stand prüfen."
            raise Meldefehler(f"{route} wurde nicht vollständig bestätigt.{hinweis}")
        return antwort


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aktion", choices=("plan", "zugang", "anmelden", "melden", "bilanz"))
    parser.add_argument("liefertag", nargs="?", type=dt.date.fromisoformat, help="JJJJ-MM-TT für plan, anmelden oder melden")
    parser.add_argument("--ladepunkt", help="Freigegebene Nummer für Verbrauch")
    parser.add_argument("--entladepunkt", help="Freigegebene Nummer für Erzeugung")
    args = parser.parse_args(argv)

    try:
        if args.aktion == "zugang":
            if args.liefertag is not None or args.ladepunkt is not None or args.entladepunkt is not None:
                parser.error("Die Zugangsprüfung benötigt keinen Liefertag und keine Zählpunktnummern.")
        elif not args.ladepunkt or not args.entladepunkt:
            parser.error("Bitte --ladepunkt und --entladepunkt angeben.")
        elif args.aktion == "bilanz":
            if args.liefertag is not None:
                parser.error("Die vorläufige Bilanz bezieht sich auf die letzten Slots. Bitte ohne Liefertag aufrufen.")
            pruefe_zaehlernummern(args.ladepunkt, args.entladepunkt)
        else:
            if args.liefertag is None:
                parser.error("Für diese Aktion einen Liefertag angeben.")
            punkte, messwerte = speicherplan(args.liefertag, args.ladepunkt, args.entladepunkt)
        if args.aktion == "plan":
            print(f"Liefertag {args.liefertag:%d.%m.%Y} · Lokaler Plan")
            for punkt, reihe in zip(punkte, messwerte["readings"], strict=True):
                werte = reihe["values"]
                (aktiv,) = (wert for wert in werte if wert["kWh"])
                print(
                    f"{punkt['displayName']} · {len(werte)} Intervalle · "
                    f"{aktiv['kWh']:g} kWh von {aktiv['from']} bis {aktiv['to']}"
                )
            return

        load_dotenv(Path.home() / ".config" / "eg-aa" / "meter-reporter.env")
        with httpx.Client(timeout=30, follow_redirects=False) as http:
            reporter = MeterReporter(
                http, os.getenv("EG_METER_ADAPTER_URL", ""), os.getenv("EG_METER_TOKEN_URL", ""),
                os.getenv("EG_METER_CLIENT_ID", ""), os.getenv("EG_METER_CLIENT_SECRET", ""),
            )
            if args.aktion == "zugang":
                reporter.adapter_aufrufen("communityBalance", {"slots": 1})
                print("Technischer Zugang für die lesende Adapterbilanz bestätigt.")
            elif args.aktion == "anmelden":
                for punkt in punkte:
                    resultat = reporter.adapter_aufrufen("registerMeteringPoint", punkt)
                    status = "bereits vorhanden" if resultat.get("created") is False else "bestätigt"
                    print(f"{punkt['displayName']} · Anmeldung {status}.")
            elif args.aktion == "melden":
                reporter.adapter_aufrufen("meterReadings", messwerte)
                print(f"Messwerte für {args.liefertag:%d.%m.%Y} bestätigt.")
            else:
                # Die Adapterbilanz kennt die letzten Slots. Den endgültigen Liefertag liefert D+1.
                vorlaeufig = reporter.adapter_aufrufen(
                    "communityBalance", {"slots": 4, "meteringPoints": [args.ladepunkt, args.entladepunkt]},
                )
                print("Vorläufige Bilanz für die letzten vier Intervalle")
                print(json.dumps(vorlaeufig, ensure_ascii=False))
    except (ValueError, OverflowError, Meldefehler) as fehler:
        parser.exit(1, f"{fehler}\n")


if __name__ == "__main__":
    main()


"""GraphQL-Client für OctoMesh."""

import datetime as dt
import os

import httpx

from data_quality import tagesfenster
from octomesh_oauth import dienst_url

ARCHIVE_ID = "ec0000000000000000000a01"

ZEITSTEMPEL_MEHRERE_ANKER = """
query($archiv: OctoObjectId!, $anker: [OctoObjectId!], $von: DateTime!, $bis: DateTime!, $nach: String) {
  streamData { transientStreamDataQuery {
    simple(archiveRtId: $archiv, rtIds: $anker, first: 1, columnPaths: ["rtId"],
      sortOrder: [{ attributePath: "window_start", sortOrder: ASCENDING },
                  { attributePath: "rtId", sortOrder: ASCENDING }],
      arg: { from: $von, to: $bis, queryMode: DEFAULT }) {
      items { rows(first: 1000, after: $nach) {
        totalCount pageInfo { hasNextPage endCursor }
        items { rtId timestamp }
      } }
    }
  } }
}
"""


def lade_zeitstempel_mehrerer_anker(abfrage, archiv, anker_ids, datum):
    """Liest die Zeitstempel sämtlicher angegebener Reihen eines Tages seitenweise."""
    von, bis = tagesfenster(datum)
    zeitstempel = {nummer: [] for nummer in anker_ids}
    variablen = {
        "archiv": archiv, "anker": list(zeitstempel),
        "von": von.isoformat(), "bis": bis.isoformat(),
    }
    cursor = None
    gelesen = 0
    while True:
        daten = abfrage(ZEITSTEMPEL_MEHRERE_ANKER, {**variablen, "nach": cursor})
        ergebnisse = daten["streamData"]["transientStreamDataQuery"]["simple"]["items"]
        if not ergebnisse and cursor is None:
            return zeitstempel
        (ergebnis,) = ergebnisse
        zeilen = ergebnis["rows"]
        for zeile in zeilen["items"]:
            zeitstempel[zeile["rtId"]].append(zeile["timestamp"])
        gelesen += len(zeilen["items"])
        seite = zeilen["pageInfo"]
        if not seite["hasNextPage"]:
            if gelesen != zeilen["totalCount"]:
                raise ValueError("Unvollständige OctoMesh-Zeitstempelliste")
            return zeitstempel
        if not zeilen["items"] or not seite["endCursor"] or cursor == seite["endCursor"]:
            raise ValueError("OctoMesh-Seitennavigation ohne Fortschritt")
        cursor = seite["endCursor"]


def lade_zeitstempel(
    datum: dt.date,
    messdaten_anker_id: str
) -> list[str]:
    """Lädt Zeitstempel einer Messreihe aus OctoMesh."""

    assets_url = dienst_url(os.environ["OCTO_ASSETS_URL"]).rstrip("/")
    token_url = dienst_url(os.environ["OCTO_TOKEN_URL"])
    tenant = os.environ["OCTO_TENANT"]
    client_id = os.environ["OCTO_CLIENT_ID"]
    client_secret = os.environ["OCTO_CLIENT_SECRET"]

    # OAuth2: Zugriffstoken anfordern
    with httpx.Client(timeout=40) as client:
        token_antwort = client.post(
            token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": "octo_api",
                "acr_values": f"tenant:{tenant}",
            },
        )

        token_antwort.raise_for_status()
        access_token = token_antwort.json()["access_token"]

        # Österreichische Tagesgrenzen in UTC umrechnen
        beginn, ende = tagesfenster(datum)

        query = """
        query($archive: OctoObjectId!, $anker: [OctoObjectId!],
              $von: DateTime, $bis: DateTime) {
          streamData {
            transientStreamDataQuery {
              simple(
                archiveRtId: $archive
                rtIds: $anker
                columnPaths: ["Amount.Value"]
                arg: {
                  from: $von
                  to: $bis
                  queryMode: DEFAULT
                }
                first: 1
              ) {
                items {
                  rows(first: 150) {
                    totalCount
                    pageInfo { hasNextPage }
                    items { timestamp }
                  }
                }
              }
            }
          }
        }
        """

        antwort = client.post(
            f"{assets_url}/tenants/{tenant}/GraphQL",
            headers={"Authorization": f"Bearer {access_token}"},
            json={
                "query": query,
                "variables": {
                    "archive": ARCHIVE_ID,
                    "anker": [messdaten_anker_id],
                    "von": beginn.isoformat(),
                    "bis": ende.isoformat(),
                },
            },
        )

        antwort.raise_for_status()
        daten = antwort.json()

    if daten.get("errors"):
        raise RuntimeError(
            "GraphQL-Abfrage fehlgeschlagen: "
            + daten["errors"][0].get("message", "Unbekannter Fehler")
        )

    ergebnis = daten["data"]["streamData"]["transientStreamDataQuery"]["simple"]
    if not ergebnis or not ergebnis["items"]:
        raise RuntimeError("OctoMesh hat kein Abfrageergebnis geliefert.")

    zeilen = ergebnis["items"][0]["rows"]

    if zeilen["pageInfo"]["hasNextPage"]:
        raise RuntimeError("Nicht alle Messwerte wurden abgerufen.")

    zeitstempel = [
        eintrag["timestamp"]
        for eintrag in zeilen["items"]
    ]

    if zeilen["totalCount"] != len(zeitstempel):
        raise RuntimeError("Anzahl der Messwerte stimmt nicht überein.")

    return zeitstempel



def lade_messdaten_anker() -> list[dict]:
    """Lädt alle EnergyMeasurement-Anker mit Zählpunkt-Zuordnung."""

    assets_url = dienst_url(os.environ["OCTO_ASSETS_URL"]).rstrip("/")
    token_url = dienst_url(os.environ["OCTO_TOKEN_URL"])
    tenant = os.environ["OCTO_TENANT"]
    client_id = os.environ["OCTO_CLIENT_ID"]
    client_secret = os.environ["OCTO_CLIENT_SECRET"]

    query = """
    query {
      runtime {
        basicEnergyEnergyMeasurement(first: 100) {
          totalCount
          pageInfo {
            hasNextPage
          }
          items {
            rtId
            obisCode
            parent(
              ckTypeIds: [
                "EnergyCommunity/Consumer"
                "EnergyCommunity/Producer"
              ]
            ) {
              items {
                ... on EnergyCommunityConsumer {
                  rtId
                  meteringPointNumber
                  name
                }
                ... on EnergyCommunityProducer {
                  rtId
                  meteringPointNumber
                  name
                }
              }
            }
          }
        }
      }
    }
    """

    with httpx.Client(timeout=40) as client:
        token_antwort = client.post(
            token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": "octo_api",
                "acr_values": f"tenant:{tenant}",
            },
        )
        token_antwort.raise_for_status()
        token = token_antwort.json()["access_token"]

        antwort = client.post(
            f"{assets_url}/tenants/{tenant}/GraphQL",
            headers={"Authorization": f"Bearer {token}"},
            json={"query": query},
        )
        antwort.raise_for_status()
        daten = antwort.json()

    if daten.get("errors"):
        raise RuntimeError(
            "GraphQL-Abfrage fehlgeschlagen: "
            + daten["errors"][0].get("message", "Unbekannter Fehler")
        )

    ergebnis = daten["data"]["runtime"]["basicEnergyEnergyMeasurement"]
    anker = ergebnis["items"]

    if ergebnis["pageInfo"]["hasNextPage"]:
        raise RuntimeError("Nicht alle Messdaten-Anker wurden geladen.")

    if len(anker) != ergebnis["totalCount"]:
        raise RuntimeError("Die Ankerliste ist unvollständig.")

    for eintrag in anker:
        if len(eintrag["parent"]["items"]) != 1:
            raise RuntimeError(
                f"Ungültige Zählpunkt-Zuordnung für {eintrag['rtId']}"
            )

    return anker

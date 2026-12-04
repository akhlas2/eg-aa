# Architektur und Daten

[Start](../README.md) · [Dashboard](dashboard.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md) · [Projektstand](projektstand.md)

## Inhaltsverzeichnis

- [Umgebungen](#umgebungen)
- [Datenflüsse](#datenflüsse)
- [Energiebilanz und Kennzahlen](#energiebilanz-und-kennzahlen)
- [Aufbau des Codes](#aufbau-des-codes)

## Umgebungen

| Umgebung | Ort | Zweck |
|---|---|---|
| Eigene EG-AA-Anwendung | `~/projekte/eg-aa` in WSL, FastAPI auf `127.0.0.1:8000` | Fachlogik, Dashboard und lokale Entwicklung |
| Lokale Datenbank | Docker Compose, PostgreSQL auf `127.0.0.1:55432` | Importierte Tagessummen für Historie und AIT sowie Viertelstundenprofile und Importprotokolle |
| Lokaler Partner-Testdienst | WSL, `127.0.0.1:8001` | Simuliert AIT und den IMC-Testmarkt |
| Lokale Kubernetes-Übung | kind-Cluster `vsct`, Kontext `kind-vsct`, Namespace `grp-uebung` | Lehr-Referenzdienst und Ausfallübungen |
| FH-Lab-Cluster | Kontext `cloud-lab`, Namespace `grp-eg-aa` | Ziel für das eigene Deployment. Der frühere Lehrdienst ist entfernt. |
| OctoMesh | Mandant `eg-aa` | Fachliche Stammdaten und Viertelstundenwerte |

Die WSL-App und die kind-Übung laufen getrennt. Das Lehrprojekt befindet sich in `~/projekte/vsct-lab-studierende/beispiele/tagessummen`. Der vorübergehende Testnamespace `eg-aa-local` samt Datenbankkopie wurde zurückgebaut. Die Entwicklung verwendet die bestehende Compose-Datenbank. [Betrieb der lokalen App](betrieb.md#lokal-starten)

## Datenflüsse

```mermaid
flowchart LR
    Browser["Browser · Dashboard"] --> API["EG-AA FastAPI · WSL 8000"]
    API -->|Tagesansichten und Abrechnung| Octo["OctoMesh · eg-aa"]
    API -->|Historie und Energieprofile| DB["PostgreSQL · Compose"]
    Octo -->|Messwerte und Tagesaggregate| Import["EG-AA-Importer"]
    Import --> DB
    AIT["Lokaler AIT-Testdienst"] -->|geschützte EG-Historie| API
    API -->|Prognoseauftrag| AIT
    API -->|Testposition| IMC["Lokaler IMC-Testmarkt"]
```

| Funktion | Datenquelle |
|---|---|
| Gewählter Liefertag, Einzeltagsbilanz und Einzeltags-Datenqualität | Direktes OctoMesh-Lesen |
| Technische API-Routen `/eg/tagessummen` und `/eg/tagesbilanz` | Dieselben OctoMesh-Tagessummen wie im Dashboard |
| Datenqualität von–bis | Zeitstempel aller erfassten Messreihen direkt aus OctoMesh, nacheinander je Liefertag |
| Zählpunktliste | Zählpunkte mit zugeordneten OctoMesh-Messreihen und Prüfstatus für den gewählten Tag |
| Nettoverlauf, Monatsprofile und Importprotokoll | Lokales PostgreSQL |
| Viertelstundenprofil eines Tages | Neueste Revisionen aus PostgreSQL. Bei Bedarf Nachimport aus OctoMesh mit Prüfung gegen vorhandene vollständige Tagessummen. |
| Verteilungsabgleich | Drei OctoMesh-Tagessummen. Die Datenqualität zeigt die Differenz zwischen G.03 und G.01T − P.01T. |
| Grundabrechnung und Kundenverlauf | OctoMesh-Stammdaten, Viertelstundenwerte mit Qualität L1/L2 und aktuelle Demotarife. Die Gesamtsicht zeigt fehlende Kundenzuordnungen. |
| EG-Historie für AIT | Vollständige EG-Tagessummen aus PostgreSQL |
| Prognose und Position | AIT liefert die Prognose. EG-AA leitet aus der Nettoenergie eine Position ab. IMC betreibt den Markt. |
| Eigene Zählermeldung | WSL-Kommando für den Labor-Adapter mit eigener Dienstidentität. Vorschau und Zugriffsmatrix sind lokal geprüft. |

EG-AA ermittelt Messreihen und ihre Zählpunkte aus den OctoMesh-Stammdaten. Der gemessene Zustand des Referenzdatensatzes umfasst **16 Zählpunkte und 36 Messreihen**. Die Zeitstempelprüfung verwendet **Europe/Vienna** für den Liefertag und UTC für Archivabfragen. Ein Tag hat normalerweise 96 Viertelstunden, bei Zeitumstellung 92 oder 100. Fehlende, doppelte und ungültige Intervallzeitpunkte werden getrennt gezählt. Eine inhaltliche Plausibilitätsprüfung sämtlicher Energiewerte gehört zum weiteren Ausbau.

Die Datenbank enthält Tagesaggregate je Mandant, Liefertag, Zählpunkt und Register. Für ausgewählte Liefertage speichert sie zusätzlich die Viertelstunden mit UTC-Endzeit, kWh und Qualitätskennzeichen. Eine Änderung am Messwert oder an der Qualität wird als neue Revision gespeichert. Der Archivimport zählt vorhandene Werte. Die unmittelbare Qualitätsabfrage prüft die tatsächlichen Zeitstempel. **Alle Daten** bezieht sich bei Nettoverlauf und Monatsprofilen auf die gespeicherten Tagessummen bis zum gewählten Stichtag.

## Energiebilanz und Kennzahlen

| Register | Bedeutung |
|---|---|
| `1-1:1.9.0 G.01` | Gemessener Verbrauch |
| `1-1:2.9.0 G.01` | Gemessene Erzeugung |
| `1-1:2.9.0 G.03` | Durch die EG gedeckter Verbrauch |
| `1-1:2.9.0 G.01T` | In die EG eingebrachte Erzeugung |
| `1-1:2.9.0 P.01T` | Überschuss aus eingebrachter Erzeugung |

- **Fehlmenge** ist Verbrauch minus Eigendeckung. **Nettoenergie** ist Überschuss minus Fehlmenge. Positiv ergibt Angebot (`OFFER`), negativ Bedarf (`DEMAND`), null eine ausgeglichene Bilanz.
- **Deckungsgrad** ist die Summe der Eigendeckung geteilt durch die Summe des Verbrauchs. **Überschussquote** ist die Summe des Überschusses geteilt durch die Summe der eingebrachten Erzeugung. Für Zeiträume gelten die Summen der vollständigen Tage.
- Für die **Grundabrechnung** zählen Viertelstundenwerte mit Qualität L1 oder L2. Die verteilte Erzeugung entspricht eingebrachter Erzeugung minus Überschuss. Die Euro-Beträge verwenden aktuelle Demotarife. Historische Tarifgültigkeit und Marktzuordnungen sind Teil der späteren Abrechnung.

[Fachliche Grundlagen und Register im Kursprojekt](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/03-energiegemeinschaft-fachlich.md)

## Aufbau des Codes

| Dateien | Aufgabe |
|---|---|
| [main.py](../backend/main.py), [index.html](../frontend/index.html) | FastAPI-Routen und Dashboard |
| [octomesh_client.py](../backend/octomesh_client.py), [data_quality.py](../backend/data_quality.py), [eg_data_quality.py](../backend/eg_data_quality.py) | Messreihen laden und Zeitstempel prüfen |
| [import_tagessummen.py](../backend/import_tagessummen.py), [tagessummen_db.py](../backend/tagessummen_db.py) | Historie importieren, speichern und auswerten |
| [viertelstunden_db.py](../backend/viertelstunden_db.py), [octomesh_oauth.py](../backend/octomesh_oauth.py) | Detailwerte versionieren und aggregieren, OctoMesh-Dienstanmeldung für Backend und Importer |
| [melde_zaehler.py](../backend/melde_zaehler.py) | Speicherplan, lesender Zugangscheck und Meldung eigener Zähler für Labor 4b |
| [tagesbilanz.py](../backend/tagesbilanz.py), [grundabrechnung.py](../backend/grundabrechnung.py) | Bilanz und Grundabrechnung berechnen |
| [auth.py](../backend/auth.py), [permissions.py](../backend/permissions.py) | Authentifizierung und Rollenprüfung |
| [ait_tagessummen.py](../backend/ait_tagessummen.py), [partner.py](../backend/partner.py), [local_partner_test.py](../backend/local_partner_test.py) | AIT-Datenfreigabe, Partner-Clients und lokaler Vertragstest |

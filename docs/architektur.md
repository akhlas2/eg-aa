# Applikationsdesign der Energiegemeinschaft EG-AA

[Start](../README.md) · [Dashboard](dashboard.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md) · [Sicherheitsmodell](sicherheit.md) · [Projektstand](projektstand.md)

**Stand 04.12.2026, abgeglichen mit Code-Commit `17c1853`.** OctoMesh liefert Stammdaten und Messwerte. Das EG-AA-Backend berechnet Bilanzen und Abrechnungen, liefert das Dashboard aus und steuert den Austausch mit den Partnerdiensten. PostgreSQL hält eine lokale Kopie der Messdaten für Historie und Auswertung. AIT und IMC werden beim lokalen Start durch einen EG-AA-Testdienst simuliert.

## Inhaltsverzeichnis

- [Umgebungen](#umgebungen)
- [Datenflüsse](#datenflüsse)
- [Ein Liefertag von der Messung bis zur Abrechnung](#ein-liefertag-von-der-messung-bis-zur-abrechnung)
- [Fachmodell](#fachmodell)
- [Energiebilanz und Kennzahlen](#energiebilanz-und-kennzahlen)
- [Aufbau des Codes](#aufbau-des-codes)

## Umgebungen

| Umgebung | Ort | Zweck |
|---|---|---|
| Eigene EG-AA-Anwendung | `~/projekte/eg-aa` in WSL, FastAPI auf `127.0.0.1:8000` | Liefert Dashboard-HTML und APIs aus. Das JavaScript im Browser ruft das EG-AA-Backend auf. |
| Lokale Datenbank | Docker Compose, PostgreSQL auf `127.0.0.1:55432` | Tagessummen, ausgewählte Viertelstundentage, Importstatus und Importläufe. Das Compose-Volume überdauert den Neustart. |
| Importer | Eigener Docker-Compose-Container im selben Projekt | Ruft OctoMesh ab und schreibt über das Compose-Netz an `postgres:5432`. |
| Lokaler Partner-Testdienst | WSL, `127.0.0.1:8001`, Pfade `/ait` und `/imc` | Simuliert AIT und den IMC-Testmarkt. Testaufträge und Marktzustand liegen im Arbeitsspeicher. |
| Lokale Kubernetes-Übung | kind-Cluster `vsct`, Kontext `kind-vsct`, Namespace `grp-uebung` | Lehr-Referenzdienst und Ausfallübungen |
| FH-Lab-Cluster | Kontext `cloud-lab`, Namespace `grp-eg-aa` | Ziel für das eigene Deployment. Der frühere Lehrdienst ist entfernt. |
| OctoMesh | Mandant `eg-aa` | Fachliche Stammdaten und Viertelstundenwerte |

Die WSL-App läuft als eigenständiger Prozess neben der kind-Übung und verwendet direkt OctoMesh. Für `cloud-lab / grp-eg-aa` sind Backend, Importer, PostgreSQL mit eigenem persistentem Speicher und ein separater Ingress-Entwurf vorbereitet. Der geplante Browserpfad führt über Ingress → Service (Port 80) → Backend (Container-Port 8080). Der Importer und das Backend nutzen dort PostgreSQL über den internen Service. Die lokale Datenbank und der FH-Speicher sind getrennt. Der FH-Import beginnt mit einem leeren Datenbestand. FH-Rollout, Partnerlauf und Browser-Anmeldung stehen aus. [Lokaler Betrieb](betrieb.md#lokal-starten) · [FH-Bereitstellung](fh-deployment.md)

## Datenflüsse

Das folgende Datenflussdiagramm (DFD) zeigt, wie die Daten im lokalen Betrieb zwischen Dashboard, Backend, Importer, Datenbank und angebundenen Diensten fließen. [DFD für den FH-Betrieb mit Vertrauensgrenzen](sicherheit.md#datenflussdiagramm-dfd-mit-vertrauensgrenzen)

Die Pfeile zeigen, **wer eine Anfrage startet**. Die Antwort läuft über dieselbe Verbindung zurück. Die Bereiche markieren die Grenzen zwischen Browser, den lokal betriebenen Komponenten und dem externen OctoMesh-Mandanten. Der Partner-Testdienst läuft lokal in einem eigenen Prozess. Für den FH-Lauf liegen AIT und IMC außerhalb der EG-AA-Anwendung.

```mermaid
flowchart LR
    Browser["Browser"]
    subgraph Local["Laptop · WSL und Docker Compose"]
        API["EG-AA FastAPI · Port 8000"]
        Import["Importer · Compose"]
        DB[("PostgreSQL · Compose")]
        subgraph Test["Partner-Testdienst · Port 8001"]
            AIT["AIT-Simulation"]
            IMC["IMC-Simulation"]
        end
    end
    subgraph Octo["OctoMesh · externer Dienst"]
        IdP["Identity-Service · OAuth"]
        Data["GraphQL · Mandant eg-aa"]
    end
    Browser -->|"Dashboard und Daten-API"| API
    API -->|"Dienst-Token"| IdP
    Import -->|"Dienst-Token"| IdP
    API -->|"Stammdaten, Tageswerte, Messreihen"| Data
    Import -->|"Archivdaten abrufen"| Data
    Import -->|"Tagessummen und Importstatus schreiben"| DB
    API -->|"Historie lesen, Tagesprofil bei Bedarf speichern"| DB
    API -->|"Prognose anfragen und abrufen"| AIT
    AIT -->|"Freigegebene EG-Tagessummen abrufen"| API
    API -->|"Testposition senden, Abschluss abrufen"| IMC
```

| Funktion | Datenquelle |
|---|---|
| Gewählter Liefertag, Einzeltagsbilanz und Einzeltags-Datenqualität | Direktes OctoMesh-Lesen |
| Technische API-Routen `/eg/tagessummen` und `/eg/tagesbilanz` | Dieselben OctoMesh-Tagessummen wie im Dashboard |
| Datenqualität von–bis | Zeitstempel aller erfassten Messreihen direkt aus OctoMesh, nacheinander je Liefertag |
| Zählpunktliste | Zählpunkte mit zugeordneten OctoMesh-Messreihen und Prüfstatus für den gewählten Tag |
| Nettoverlauf, Monatsprofile und Importprotokoll | Lokales PostgreSQL |
| Viertelstundenprofil eines Tages | Neueste Revisionen aus PostgreSQL. Ein expliziter Nachimport verlangt vollständige gespeicherte Tagessummen. Das Backend holt dann die Viertelstunden aus OctoMesh, prüft sie gegen die Tagessummen und speichert sie. |
| Verteilungsabgleich | Drei OctoMesh-Tagessummen. Die Datenqualität zeigt die Differenz zwischen G.03 und G.01T − P.01T. |
| Grundabrechnung und Kundenverlauf | OctoMesh-Stammdaten, Viertelstundenwerte mit Qualität L1/L2 und aktuelle Demotarife. Die Gesamtsicht zeigt fehlende Kundenzuordnungen. |
| EG-Historie für AIT | Vollständige EG-Tagessummen aus PostgreSQL |
| Prognose und Position | Der lokale Partnerdienst liefert die Testprognose. EG-AA leitet daraus die Position ab. Der simulierte IMC-Markt bestätigt sie und liefert nach Abschluss die Geschäfte. |
| Positionsvergleich | Die bestätigte IMC-Positionsmenge kommt aus dem Markt. Das Ist desselben Liefertags kommt aus der vollständigen gespeicherten PostgreSQL-Tagesbilanz. |
| Eigene Zählermeldung | Separates WSL-Kommando für den Labor-Adapter. Vorschau und Zugriffsmatrix sind lokal geprüft. Für die Meldung in OctoMesh ist der Meldezugang offen. |

EG-AA ermittelt Messreihen und ihre Zählpunkte aus den OctoMesh-Stammdaten. Der gemessene Zustand des Referenzdatensatzes umfasst **16 Zählpunkte und 36 Messreihen**. Die Zeitstempelprüfung verwendet **Europe/Vienna** für den Liefertag und UTC für Archivabfragen. Ein Tag hat normalerweise 96 Viertelstunden, bei Zeitumstellung 92 oder 100. Fehlende, doppelte und ungültige Intervallzeitpunkte werden getrennt gezählt. Eine inhaltliche Plausibilitätsprüfung sämtlicher Energiewerte gehört zum weiteren Ausbau.

Die Datenbank enthält Tagesaggregate je Mandant, Liefertag, Zählpunkt und Register. Für ausgewählte Liefertage speichert sie zusätzlich die Viertelstunden mit UTC-Endzeit, kWh und Qualitätskennzeichen. Eine Änderung am Messwert oder an der Qualität wird als neue Revision gespeichert. Der Archivimport zählt vorhandene Werte. Die unmittelbare Qualitätsabfrage prüft die tatsächlichen Zeitstempel. **Alle Daten** bezieht sich bei Nettoverlauf und Monatsprofilen auf die gespeicherten Tagessummen bis zum gewählten Stichtag.

## Ein Liefertag von der Messung bis zur Abrechnung

1. **Messung und Verteilung.** OctoMesh hält die Viertelstundenwerte. Die Laborplattform schreibt die endgültige Verteilung für den Liefertag D beim Lauf D+1. EG-AA liest diese Register. Das Dashboard prüft Datenlücken und die Verteilungsgleichung.
2. **Historie.** Der automatische Import arbeitet frühestens ab 20:30 UTC mit dem Vortag als jüngstem abgeschlossenem Tag. Er berücksichtigt ein Korrekturfenster der letzten sieben Tage und holt bei Bedarf ältere fehlende Tage seit dem letzten gespeicherten Tag nach. Für den AIT-Abruf fasst das Backend vollständige Tagesaggregate der EG zusammen.
3. **Prognose vor dem Handel.** Für eine Prognose von D reicht die Historie höchstens bis D−2. Das Backend schickt Auftrags-ID, EG-Kennung und Liefertag an AIT und ruft das Ergebnis über dieselbe Auftrags-ID ab. Im lokalen Ablauf holt der Testdienst die Historie über die geschützte EG-API.
4. **Tagesposition und Abschluss.** Aus der prognostizierten Nettoenergie entsteht ein Angebot bei positivem Vorzeichen oder ein Bedarf bei negativem Vorzeichen. Der lokale Versand prüft Marktstatus und Marktschluss. Die stabile Anfragenummer schützt vor doppelter Einreichung derselben Position. Nach Marktschluss und Abrechnung liest EG-AA die eigene bestätigte Position und die dazugehörigen Geschäfte. Der Versand an den FH-Markt fehlt im aktuellen Code.
5. **Vergleich und Mitgliederabrechnung.** EG-AA vergleicht die bestätigte Positionsmenge mit dem gespeicherten Ist für D. Die gehandelte Menge kann bei einer Teilzuteilung abweichen. Für die Euro-Zuordnung verwendet EG-AA die Geschäfte des Markts und die Abrechnungsregister aus OctoMesh. Kaufkosten gehen nach ungedecktem Verbrauch an die Verbraucher, Verkaufserlöse nach gemessenem Überschuss an die Erzeuger. [Schnittstellen](schnittstellen.md#position-am-imc-testmarkt) · [Lokaler Ablauf](m3-testprotokoll.md)

## Fachmodell

```mermaid
flowchart LR
    EG["Energiegemeinschaft"]
    Kunde["Kunde"]
    Anlage["Anlage"]
    ZP["Zählpunkt · Verbrauch oder Erzeugung"]
    Teilnahme["Teilnahmezeitraum und Aufteilungsfaktor"]
    Reihe["Messreihe · Zählpunkt und OBIS-Register"]
    Wert["Viertelstundenwert · Intervall, kWh, Qualität"]
    Tarif["EG-Tarif"]
    Abr["Grundabrechnung · Kunde und Liefertag"]
    Pos["IMC-Position · EG und Liefertag"]
    Deal["IMC-Geschäft · Menge, Preis und Betrag"]
    EG -->|"führt"| Kunde
    Kunde -->|"hat zugeordnete"| Anlage
    Anlage -->|"umfasst"| ZP
    ZP --> Teilnahme
    ZP -->|"hat Register mit"| Reihe
    Reihe --> Wert
    Kunde --> Abr
    Wert --> Abr
    EG --> Tarif
    Tarif --> Abr
    EG --> Pos
    Pos -->|"kann mehrere Abschlüsse haben"| Deal
    Deal -->|"fließt in Marktanteile ein"| Abr
```

- Die fachliche Kundennummer dient der Anzeige. Die Abrechnung verknüpft Kunde, Anlage und Zählpunkt über OctoMesh-Objekt-IDs. Ein gemeldeter Zählpunkt besitzt eine separate Zählpunktnummer. Eine Messreihe hat eine eigene Anker-ID.
- Bei der Abrechnung zählt der **Beginn des Intervalls** innerhalb eines Teilnahmezeitraums. Für Zählpunkte im Zustand `NEW` ohne Teilnahmezeitraum wird keine Messung erwartet. Bei älteren Bestandsdaten ohne hinterlegten Teilnahmezeitraum erwartet das Backend vorsorglich alle Intervalle. Der **Aufteilungsfaktor** ist eine Stammdateneinstellung für die Teilnahme. EG-AA verwendet die bereits verteilten OctoMesh-Register für die Abrechnung.
- PostgreSQL identifiziert Tagessummen über Mandant, Liefertag, Zählpunkt und Register. Bei Detailmessungen kommen Intervallende in UTC und Revision hinzu. Kundenabrechnung und Marktanteile werden bei der Abfrage berechnet. Die aktuelle Euro-Vorschau für die Grundabrechnung verwendet EG-Demotarife. Die Marktabrechnung übernimmt die separaten Preise aus den bestätigten Geschäften.
- **Dashboard-Benutzer und Kunden sind eigene Entitäten.** Für die Einzelprüfung ordnet das Backend einer Benutzeridentität erlaubte Zählpunkt-IDs zu. Die Kundennummer dient dabei keiner Anmeldung. [Rollen und Zugriffsgrenzen](sicherheit.md#zugriffsgrenzen)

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
- Für die **Grundabrechnung** zählen Viertelstundenwerte mit Qualität L1 oder L2. Die verteilte Erzeugung entspricht eingebrachter Erzeugung minus Überschuss. Die Euro-Vorschau verwendet aktuelle Demotarife. Die lokal geprüfte Marktabrechnung zeigt bestätigte Geschäfte und die berechneten Marktanteile separat.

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

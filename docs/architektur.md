# Applikationsdesign der Energiegemeinschaft EG-AA

[Start](../README.md) · [Kubernetes](fh-deployment.md) · [DFD und Risiken](sicherheit.md) · [Schnittstellen](schnittstellen.md)

EG-AA ist die Anwendung der Gruppe AA für den OctoMesh-Mandanten `eg-aa`. Die FH simuliert und verteilt Energie. EG-AA prüft die Ergebnisse, berechnet die Tagesbilanz und rechnet die zugeteilte Energie je Kunde ab. Der Tageswert verbindet die Viertelstunden innerhalb der EG mit der Prognose und dem Markt.

## Datenflüsse

```mermaid
flowchart TB
    User["Person im Browser"] -->|Portal per HTTPS| Web
    AIT["AIT-Dienstclient"] -->|GET Tagessummen| Api
    subgraph EG["FH · grp-eg-aa"]
        subgraph App["Ein FastAPI-Backend"]
            Web["Dashboard und Portal-Sitzung"] --> F["Rollen, Qualität, Bilanz, Abrechnung"]
            Api["AIT-Tokenprüfung und D−2-Filter"]
        end
        I["Automatischer Importer"] -->|Tagessummen und Laufprotokoll| DB[("PostgreSQL 16")]
        DB -->|Register je Tag| Api
        DB -->|Kundenkonten| Web
        DB -->|Historie und Profile| F
        F -->|Detailimport auf Anforderung| DB
    end
    ID["OctoMesh Identity"] -->|Login und Signaturschlüssel| App
    ID -->|Diensttoken| I
    ID -->|Diensttoken| AIT
    OM["OctoMesh GraphQL · eg-aa"] -->|Messreihen und Teilnahme| I
    OM -->|Stammdaten, Tarife und Messwerte| F
    F -.->|Prognoseauftrag und Status| P["AIT-Prognose"]
    F -.->|Position und Marktabschluss| M["IMC-Markt"]
```

Durchgezogene Pfeile zeigen Datenbezüge und Aufrufe im realen Betrieb. Der AIT-Abruf ist mit dem vorgesehenen Dienstclient von EG-AA aus geprüft. Gestrichelte Partnerflüsse sind bisher lokal simuliert. Der gemeinsame Lauf mit den Partnerdiensten steht aus. [AIT-Sequenz](ait-tagessummen.md#anfrageablauf) · [Lokaler Prognoseablauf](schnittstellen.md#eg-aa-fragt-eine-prognose-an)

## Öffentliche Zugänge

Beide Hostnamen führen über denselben Kubernetes-Service zum selben FastAPI-Backend. Das [Portal](https://eg-aa-portal.machasing.com/dashboard) bedient Browser und OIDC-Callback. Der technische Host `eg-aa-backend.machasing.com` stellt `/healthz` und die geschützte Route `/ait/v1/tagessummen` bereit. Die an die Betreuung übermittelte Adresse bleibt erhalten. [Ingress-Regeln](fh-deployment.md#architektur-im-fh-cluster) · [Dash0-Nachweis](m3-testprotokoll.md#dash0)

## Umgebungen

| Aufgabe | Lokal in WSL | FH-Cluster |
|---|---|---|
| Dashboard, API und Sitzung | FastAPI auf `localhost:8000` | `eg-aa-backend` auf 8080 hinter dem [Service und drei Ingressen](fh-deployment.md) |
| Daten | Compose-Importer und PostgreSQL auf lokalem Volume, vom Host über 55432 | Eigenständiger Importer, PostgreSQL über Headless Service und PVC |
| Partner | `local_partner_test` auf 8001, Aufträge und Geschäfte im RAM | AIT liest freigegebene Historie. Ausgehende Partnerziele fehlen |
| Zugang | OctoMesh-OIDC und lokale EG-AA-Kundenkonten | OctoMesh-OIDC und separate EG-AA-Kundenkonten in FH. Beide Testmodi aus |

## Ein Liefertag von der Messung bis zur Abrechnung

1. **Vor Marktschluss** darf AIT für den Prognosetag D höchstens Historie bis D−2 erhalten. EG-AA leitet aus der prognostizierten Nettomenge eine Tagesposition ab. Den Versand und Abschluss gibt es bisher am lokalen Testmarkt.
2. **Nach D** liefert OctoMesh zunächst Rohdaten und abends die D+1-Verteilung. Der Importer speichert je teilnehmendem Zählpunkt und Register Mengen, Abdeckung und Qualitätszähler in `tagessummen`. `importstatus` und `importlaeufe` dokumentieren Fortschritt und Einzelversuche. Ein erfolgreicher Import kann Lücken enthalten.
3. **Beim Abruf** lesen Übersicht, Qualitätsprüfung und Grundabrechnung direkt aus OctoMesh. Für Verläufe, Monatsprofile, Ist-Vergleich und AIT nutzt das Backend PostgreSQL. Die vierte Tabelle `viertelstunden` enthält gezielt nachgeladene Tagesprofile mit Revisionen. [Zeitachse und Lücken](liefertage.md)
4. **Bei der Abrechnung** bewertet EG-AA L1/L2 und trennt EG-Tarife und gehandelte Mengen. Der lokale Testfall zeigt, wie ein abgerechnetes Geschäft anteilig auf Mitglieder entfällt. [Verteilungsregel](schnittstellen.md#marktgeschäfte-in-der-lokalen-abrechnung)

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
    Pos["IMC-Position · lokaler Testmarkt"]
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
    EG -.-> Pos
    Pos -->|"kann mehrere Abschlüsse haben"| Deal
    Deal -.->|"fließt in Marktanteile ein"| Abr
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
| [portal_oidc.py](../backend/portal_oidc.py), [dashboard_demo.py](../backend/dashboard_demo.py) | Persönliche Anmeldung und getrennte lokale Rollen-Demo |
| [dashboard_liefertag.py](../backend/dashboard_liefertag.py), [marktabrechnung.py](../backend/marktabrechnung.py) | Datenstand und Vorschau, Aufteilung der Marktgeschäfte |

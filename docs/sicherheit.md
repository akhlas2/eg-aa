# Sicherheitsmodell und Prüfplan

[Applikationsdesign und Fachmodell](architektur.md) · [Schnittstellen](schnittstellen.md) · [M3-Testprotokoll](m3-testprotokoll.md) · [FH-Bereitstellung](fh-deployment.md)

**Stand 04.12.2026 · Codebasis `17c1853`.** Geltungsbereich sind Browser, FastAPI-Backend, Importer, PostgreSQL und die EG-AA-Seite der Schnittstellen zu OctoMesh, AIT und IMC. Der lokale Partnerdienst liefert Prüfnachweise für die Vertragsintegration. Für den FH-Betrieb zählen die bereitgestellte Konfiguration und die vereinbarten Partnerdienste als eigene Prüfumgebung.

## Datenklassifikation

Die Einstufung ist ein Vorschlag für die Abstimmung mit dem Security-Board. Aufbewahrung, Zugriff auf Sicherungen und Löschfristen sind für den FH-Betrieb je Datenklasse zu vereinbaren.

| Klasse | Daten | Zuständigkeit und Umgang |
|---|---|---|
| Öffentlich | Freigegebener Quellcode, veröffentlichte Schnittstellenbeschreibung und Beispiele mit Testdaten | EG-AA pflegt die öffentliche Projektdokumentation. |
| Intern | Importstatus, technische Betriebsdaten und Entwurfsdokumente | EG-AA und für den Betrieb zuständige FH-Rollen. Bei Fehlermeldungen, Logs und Traces prüfen, welche Felder tatsächlich gespeichert werden. |
| Vertraulich · Gemeinschaft | Freigegebene EG-Tagessummen, Prognose, Positionen, Preise und Geschäfte auf Gemeinschaftsebene | EG-AA verwaltet die Freigabe. AIT erhält die freigegebenen Aggregate. IMC erhält die Tagesposition und stellt EG-AA die zugehörigen Handelsdaten bereit. |
| Vertraulich · Personenbezug | Kunden- und Anlagenzuordnung, Zählpunkt-IDs, einzelne Lastgänge, Zählpunkt-Tagessummen und Kundenabrechnung | OctoMesh ist die Quelle. EG-AA verarbeitet diese Daten für Betrieb und Abrechnung. Die EG-Adminrolle erhält die Gesamtsicht. Die Mitgliedsrolle erhält die Qualitätsprüfung der zugeordneten Messreihen. |
| Streng vertraulich · Zugangsdaten | API-Schlüssel, OAuth-Client-Secrets, Zugriffstokens, Datenbankpasswort und private Kubernetes-Zugangsdaten | Zugriff auf den vorgesehenen Dienst und die zuständigen Betreiber begrenzen. Lokale Konfiguration und FH-Secrets geschützt bereitstellen. Logs, Traces, Git und Browser-Build auf versehentliche Offenlegung prüfen. |

Die Einstufung gilt auch für abgeleitete Kopien. PostgreSQL-Backups können personenbezogene Einzelmessungen und Tagessummen je Zählpunkt enthalten. Die AIT-Antwort enthält Aggregate auf EG-Ebene. [Datenquellen und Speicherumfang](architektur.md#datenflüsse)

**Ergänzung vom 07.12.2026.** Der eigene Dienst läuft intern im FH-Cluster. Der [FH-Rollentest](m3-testprotokoll.md#rollen--und-dienstprüfung-in-fh--07122026) bestätigt die Einschränkungen der separaten Demo und den Schutz der technischen API. Für den regulären Browser-Zugang stehen OIDC, echte FH-Testidentitäten und die PostgreSQL-Netzwerkregel als separate Nachweise aus.

## Zugriffsgrenzen

### Datenflussdiagramm (DFD) mit Vertrauensgrenzen

Das Diagramm zeigt, welche Daten EG-AA im geplanten FH-Betrieb zwischen Browser, FH-Namespace und externen Diensten austauscht. Diese Übergänge über Vertrauensgrenzen sind die Grundlage für das [STRIDE-Bedrohungsmodell](#stride-bedrohungsmodell-v1).

```mermaid
flowchart LR
    Browser["Browser"]
    IdP["Identitätsdienst"]
    Octo["OctoMesh-Daten · eg-aa"]
    AIT["AIT-Dienst"]
    IMC["IMC-Testmarkt"]
    subgraph FH["FH-Namespace grp-eg-aa · interne Dienste und geplanter Ingress"]
        Ingress["Ingress und interner Service"]
        API["EG-AA-Backend · Rollen und Objektzugriff"]
        Import["Importer"]
        DB[("PostgreSQL · interner Service und Volume")]
    end
    Browser -.->|"Browser-Anmeldung · offen"| IdP
    Browser -.->|"Dashboard über HTTPS · offen"| Ingress
    Ingress -.-> API
    API -.->|"Öffentliche Signaturprüfschlüssel"| IdP
    API -.->|"OctoMesh-Diensttoken und GraphQL"| Octo
    Import -.->|"OctoMesh-Diensttoken und Archivabfragen"| Octo
    API -.->|"Historie lesen, ausgewählte Profile schreiben"| DB
    Import -.->|"Tagessummen und Importstatus schreiben"| DB
    AIT -.->|"EG-Historie mit separatem Bearer-Schlüssel"| Ingress
    API -.->|"Prognoseauftrag und Status mit AIT-Zugang"| AIT
    API -.->|"Eigene Geschäfte lesen · Positionsversand offen"| IMC
```

Die gestrichelten Pfeile skizzieren die FH-Datenflüsse. Backend, Importer und Datenbank laufen intern. Ingress, Browser-Anmeldung und die echten Partnerpfade sind vorgesehen. Der technische OctoMesh-Zugang, die FH-Browser-Anmeldung und die Partnerzugänge haben jeweils eigene Aufgaben und Zugangsdaten. Die Netzwerkgrenze ersetzt keine Berechtigungsprüfung im Backend.

| Übergang | Aktuelle Durchsetzung | FH-Prüfung |
|---|---|---|
| Browser → EG-AA | Lokal prüft das Backend den Entwicklungsmodus und Loopback-Zugriff. Das Rollen-Cookie dient der lokalen Demo. Für Bearer-Zugriffe prüft das Backend Benutzeridentität und Adminrolle an der Gesamt-API. | Ingress mit HTTPS konfigurieren und die echte Browser-Anmeldung anbinden. Anlagen, Abrechnung und Profile über die Adminroute, die Mitgliedsprüfung über die jeweilige Einzelroute prüfen. |
| Identitätsdienst → EG-AA | Konfigurierte JWKS-Quelle, RS256, Aussteller, Audience, Client, Ablaufdatum und EG-Mandant werden im Backend geprüft. Erlaubte Zählpunkte der Mitgliedsrolle kommen aus einer serverseitigen Zuordnung zur Benutzer-ID. | Testidentitäten, Rollen und Zuordnung mit der FH abstimmen. Erlaubte und abgewiesene Zugriffe mit den vorgesehenen Identitäten belegen. |
| Technischer Client oder AIT → EG-AA | Technische Fachrouten verwenden `X-API-Key`. AITs Historienroute hat einen eigenen Bearer-Schlüssel und gibt ausschließlich vollständige EG-Tagesaggregate zurück. | Separaten AIT-Zugang und dessen Freigabe mit AIT prüfen. Geltungsbereich der Schlüssel dokumentieren. |
| EG-AA und Importer → OctoMesh | OAuth-Client-Credentials für den konfigurierten Mandanten. Der Zugriff auf Stammdaten und Archiv erfolgt über GraphQL. Eigene Meldungen laufen über das getrennte Labor-Kommando. | Dienstrechte für lesende Pfade und separaten Meldezugang mit der Betreuung bestätigen. |
| EG-AA und Importer → PostgreSQL | Lokal bindet der veröffentlichte Port an Loopback. FH-Manifeste sehen einen internen Service und eine PostgreSQL-Ingress-NetworkPolicy vor. Backend und Importer verwenden die konfigurierte Datenbankrolle. | Wirksamkeit der Netzrichtlinie und Datenbankzugriffe im FH-Zielnamespace belegen. Berechtigungen der DB-Rolle für Lesen und die erforderlichen Schreibvorgänge prüfen. |
| EG-AA → AIT und IMC | AIT nutzt einen ausgehenden Bearer-Schlüssel, IMC einen API-Schlüssel. Außerhalb der lokalen Simulation verlangt der Partnerclient HTTPS. IMC-Lesezugriffe verwenden die konfigurierte eigene Gemeinschafts-ID. Der Positionsversand ist auf die lokale Simulation begrenzt. | Dienstidentitäten, Ziele und Rechte abstimmen. Den Positionsversand für den zugewiesenen FH-Testmarkt separat umsetzen und prüfen. |

[Rollen und Dienstzugänge im Detail](schnittstellen.md#benutzer-und-dienstzugriffe) · [Lokales Datenflussdiagramm](architektur.md#datenflüsse)

## STRIDE-Bedrohungsmodell v1

Die Priorität gibt an, in welcher Reihenfolge EG-AA den jeweiligen Schutz überprüfen sollte. Die Einträge sind mögliche Risiken. Der Nachweis nennt vorhandene Tests oder die noch ausstehende Prüfung.

| STRIDE | Risiko am Datenfluss | Schutz im aktuellen Stand | Nächster Nachweis |
|---|---|---|---|
| **S · Identitätsvortäuschung** | Eine Anfrage wird dem falschen Benutzer, Dienst oder Mandanten zugerechnet. | Signatur- und Claimprüfung für Benutzer. Eigener Schlüssel für AIT, gesonderte Partnerzugänge. | Hoch · Abweisung ungültiger und fremder Testidentitäten ist lokal belegt. Mit FH-Aussteller und zugewiesenen Testrollen wiederholen. [Token-Tests](../backend/test_oidc_api.py) |
| **T · Manipulation** | Ein abweichender Prognoseauftrag oder falsches Handelsgeschäft verfälscht Bilanz oder Abrechnung. | EG-AA prüft Auftrags-ID, EG, Liefertag, Stichtag D−2 und die Zuordnung von Geschäften zur eigenen Position. Beträge werden vor der centgenauen Aufteilung geprüft. | Hoch · Lokale Vertragstests decken abweichende Antworten ab. Die Prüfung mit den bestätigten FH-Partnern steht aus. [Partner-Tests](../backend/test_partner.py) · [Abschlusstests](../backend/test_imc_abschluss.py) |
| **R · Abstreitbarkeit** | Eine freigegebene Aktion oder Änderung lässt sich später keiner Person und keinem Auftrag zuordnen. | Importlauf-ID, Prognose-ID und Markt-Positions-ID liefern fachliche Bezugspunkte. Importläufe werden in PostgreSQL erfasst. | Mittel · Für privilegierte Aktionen und abgewiesene Zugriffe die Zuordnung über Identität, Zeitpunkt, Aktion und Ergebnis in Dash0 festlegen und nachweisen. |
| **I · Offenlegung** | Individuelle Werte gelangen an andere Mitglieder, Partner oder in Betriebsprotokolle. | Serverseitige Zählpunktzuordnung. AIT-Route liefert EG-Aggregate. Fehlende Berechtigungen für Gesamtansichten und Einzelobjekte werden lokal abgewiesen. | Hoch · Auf FH Benutzer-, Partner- und Protokollzugriffe überprüfen. Sicherungen und Aufbewahrung in die Datenklassifikation aufnehmen. [AIT-Tests](../backend/test_ait_tagessummen.py) · [Benutzer-API-Tests](../backend/test_benutzer_api.py) |
| **D · Dienstverweigerung** | Datenquelle, Partner oder Datenbank antworten zu spät oder fallen aus. | Client-Timeouts, maximal 31 Tage beim technischen Tagessummenabruf, Importprotokoll und definierte Fehlerzustände. Beim geprüften DB-Ausfall bleibt der Prozess erreichbar. | Mittel · Der separate Qualitätsstream prüft die Datumsreihenfolge und hat aktuell keine feste Höchstzahl an Tagen. Sinnvolle Bereichsgrenze und Überwachung abstimmen. Wiederanlauf und Importstatus in der Zielumgebung prüfen. [Ausfallnachweis](betrieb.md#postgresql-ausfall-prüfen) |
| **E · Rechteausweitung** | Ein Mitglied erreicht eine Adminfunktion oder der lokale Entwicklungszugang ist im FH-Betrieb aktiv. | Gesamt-API prüft die Adminrolle im Backend. FH-Manifeste deaktivieren Demo- und Partner-Testmodus. | Hoch · Mit FH-Rollen den Zugriff auf Übersicht, Abrechnung, Nachimport und Prognose prüfen. Die tatsächlich ausgerollte Konfiguration belegen. [Dashboard-Tests](../backend/test_dashboard.py) |

## OWASP-ASVS-Prüfplan

Die [Level-1-Matrix](asvs-level-1.md) ordnet alle 70 Anforderungen der Version 5.0.0 dem Projekt zu. Sie nennt die Nachweise aus Code und Tests, Abweichungen sowie offene Aufgaben für EG-AA und den FH-Identitätsdienst. Die konkreten Prüfungen für den nächsten Durchgang stehen am [Ende der Matrix](asvs-level-1.md#nächste-prüfungen).

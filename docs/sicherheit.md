# Sicherheitsmodell und Prüfplan

[Applikationsdesign und Fachmodell](architektur.md) · [Schnittstellen](schnittstellen.md) · [M3-Testprotokoll](m3-testprotokoll.md) · [FH-Bereitstellung](fh-deployment.md)

**Stand 13.12.2026** · Das Modell umfasst die produktiv erreichbaren FH-Routen im Labor, den lokalen Simulator und die Vertrauensgrenzen zu den Partnern. [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) · [FH-Bestand](fh-deployment.md)

## Datenklassifikation

Die Einstufung ist ein Vorschlag für die Abstimmung mit dem Security-Board. Aufbewahrung, Zugriff auf Sicherungen und Löschfristen sind für den FH-Betrieb je Datenklasse zu vereinbaren.

| Klasse | Daten | Zuständigkeit und Umgang |
|---|---|---|
| Öffentlich | Freigegebener Quellcode, veröffentlichte Schnittstellenbeschreibung und Beispiele mit Testdaten | EG-AA pflegt die öffentliche Projektdokumentation. |
| Intern | Importstatus, technische Betriebsdaten und Entwurfsdokumente | EG-AA und für den Betrieb zuständige FH-Rollen. Bei Fehlermeldungen, Logs und Traces prüfen, welche Felder tatsächlich gespeichert werden. |
| Vertraulich · Gemeinschaft | Freigegebene EG-Tagessummen, Prognose, Positionen, Preise und Geschäfte auf Gemeinschaftsebene | EG-AA verwaltet die Freigabe. AIT erhält die freigegebenen Aggregate. Der lokale IMC-Testdienst verarbeitet Tagespositionen und Geschäfte. |
| Vertraulich · Personenbezug | Kunden- und Anlagenzuordnung, Zählpunkt-IDs, einzelne Lastgänge, Zählpunkt-Tagessummen und Kundenabrechnung | OctoMesh ist die Quelle. EG-AA verarbeitet diese Daten für Betrieb und Abrechnung. Die EG-Adminrolle erhält die Gesamtsicht. Die Mitgliedsrolle erhält die Qualitätsprüfung der zugeordneten Messreihen. |
| Streng vertraulich · Zugangsdaten | API-Schlüssel, OAuth-Client-Secrets, Zugriffstokens, Datenbankpasswort und private Kubernetes-Zugangsdaten | Zugriff auf den vorgesehenen Dienst und die zuständigen Betreiber begrenzen. Lokale Konfiguration und FH-Secrets geschützt bereitstellen. Logs, Traces, Git und Browser-Build auf versehentliche Offenlegung prüfen. |

Die Einstufung gilt auch für abgeleitete Kopien. PostgreSQL-Backups können personenbezogene Einzelmessungen und Tagessummen je Zählpunkt enthalten. Die AIT-Antwort enthält Aggregate auf EG-Ebene. [Datenquellen und Speicherumfang](architektur.md#datenflüsse)

## Zugriffsgrenzen

### Datenflussdiagramm (DFD) mit Vertrauensgrenzen

```mermaid
flowchart TB
    subgraph A["Externe Aufrufer"]
        U["Browser"]
        C["AIT · eg-aa-ait"]
        T["Technischer Betreiber"]
    end
    subgraph B["FH · grp-eg-aa"]
        P["Portal-Ingress"]
        H["Health-Ingress"]
        R["AIT-Ingress"]
        subgraph App["FastAPI · Autorisierung je Route"]
            O["OIDC-Sitzung und Rollen"]
            F["Fachlogik und Objektprüfung"]
            K["X-API-Key"]
            J["Diensttoken und D−2"]
            L["Prozessstatus"]
        end
        I["Importer"]
        D[("PostgreSQL · PVC")]
    end
    subgraph X["OctoMesh · eg-aa"]
        ID["Identity"]
        G["GraphQL und Archive"]
    end
    U <-->|HTTPS und Cookie| P
    P --> O
    O <-->|Code, ID-Token, UserInfo| ID
    O --> F
    T -->|intern über Service| K
    K --> F
    U -->|HTTPS| H --> L
    C <-->|Client Credentials und Token| ID
    C <-->|HTTPS · Anfrage und EG-Aggregate| R
    R --> J
    ID -->|JWKS| J
    D -->|Register| J
    F <-->|Historie und Detailimport| D
    ID -->|eg-aa-api| F
    ID -->|eg-aa-api| I
    G -->|Stammdaten und Messwerte| F
    G -->|Teilnahme und Messwerte| I
    I -->|Summen und Laufstatus| D
    F -.->|lokal simuliert| Sim["AIT und IMC auf Loopback"]
```

TLS endet am FH-Ingress. Die Anwendung prüft selbst jede Fachberechtigung. Der interne Service ist auch innerhalb des Clusters ein eigener Zugangsweg. Ein Namespace allein garantiert keine Netzwerkisolation. Die vorbereitete PostgreSQL-Regel würde TCP 5432 auf entsprechend markierte Pods desselben Namespace beschränken. Die Durchsetzung steht aus.

### Persönliche Anmeldung

```mermaid
sequenceDiagram
    actor B as Browser
    participant E as EG-AA-Backend
    participant O as OctoMesh Identity
    B->>E: GET /auth/login
    E-->>B: 303 mit state, nonce, PKCE S256 und tenant:eg-aa
    B->>O: Persönliche Anmeldung
    O-->>B: Redirect mit Code und state
    B->>E: GET /callback/ mit Login-Cookie
    E->>E: Host und einmaligen Anmeldezustand prüfen
    E->>O: Code, Verifier und Secret von eg-aa-portal
    O-->>E: ID-Token und Access-Token
    E->>E: Signatur, Issuer, Audience, Zeit und nonce prüfen
    opt Name oder Rolle fehlt
        E->>O: UserInfo
        O-->>E: Attribute für dieselbe sub
    end
    E->>E: Rolle bestimmen und Sitzung speichern
    E-->>B: HttpOnly-Cookie und 303 auf /dashboard
    B->>E: Fachanfrage mit Cookie
    E-->>B: Daten nach Rolle und Objektprüfung
    B->>E: POST /auth/logout mit passendem Origin
    E-->>B: Sitzung und Cookie löschen, ggf. Abmeldung bei OctoMesh
```

Der Portal-Client ist an `eg-aa` gebunden. Der Code prüft `tenant_id`, sofern vorhanden, und fordert den Mandanten beim Login und beim Code-Tausch explizit an. Die Sitzung läuft bis zum ID-Token-Ablauf oder maximal eine Stunde. Ihr zufälliger Schlüssel liegt im Cookie mit `SameSite=Lax`, in FH zusätzlich `Secure` und `__Host-`. Ein Neustart verwirft den prozesslokalen Zustand. Mehrere Replikate hätten getrennte Sitzungen. Logout prüft den Origin. Für ausgewählte Schreibaktionen verlangt das Backend `X-EG-AA-Action: 1`.

### EG-AA-Kundenkonten

Nur OIDC-Admins verwalten Zugänge für bestehende Kunden. Das Backend bindet jede Kundensitzung an Mandant, Kundennummer und OctoMesh-ID und prüft die Anlagenzuordnung bei jedem Datenabruf. Kunden erhalten keine allgemeinen Messreihen- oder Adminrechte. Ein EG-AA-Konto vergibt keine OctoMesh-Rolle.

Die Datenbank speichert Salz und scrypt-Hash. Beim Anlegen und Zurücksetzen hinterlegt PostgreSQL eine Frist von fünf Kalendermonaten. Ein erfolgreicher persönlicher Wechsel hebt sie auf. [Frist und Bestandskonten](betrieb.md#persönliches-kundenpasswort)

Die [lokale Sperrliste](../backend/passwortsperre.sha256) enthält 9.728 eindeutige SHA-256-Vergleichswerte aus [CommonPasswordsByPolicy, Top 1M, Mindestlänge 15](https://github.com/gsuberland/CommonPasswordsByPolicy/blob/459da3a11ea093b2bbb5d4d7b50588642f770f97/from-top-1M/pwlist_cc_len15_cls1.txt). Für ein Update gültige UTF-8-Zeilen mit 15 bis 128 Zeichen wählen, äußere Leerzeichen entfernen, `casefold()` anwenden und die SHA-256-Hexwerte sortiert ohne Duplikate speichern. Der Abgleich erfolgt beim Wechsel und bei der Zufallsgenerierung im Backend. Die tatsächliche Passwortprüfung verwendet unveränderte Eingaben.

Anmeldung und Passwortwechsel erlauben pro Prozess innerhalb einer Minute fünf Fehlversuche je Kundennummer und insgesamt 30. Passwortwechsel, Reset und Sperre beenden die bisherigen Sitzungen dieses Kontos. Sitzungsdauer höchstens eine Stunde. In FH gelten HTTPS, Host-Cookie und die getrennte FH-Datenbank. Bei mehreren Replikaten müssten Sitzungen, Sperren und Fehlversuche gemeinsam verwaltet werden.

### Dienstidentitäten

| Zugang | Zweck und Grenze |
|---|---|
| `eg-aa-api` | Backend und Importer holen mit `client_credentials`, `scope=octo_api` und `acr_values=tenant:eg-aa` ein Token für OctoMesh. Getrennt davon schützt `X-API-Key` die interne technische EG-API. |
| `eg-aa-ait` | [AIT-Abruf](ait-tagessummen.md#anfrageablauf) nur für die exakte Client-ID und `tenant_id=eg-aa`. Die API weist Tokens mit Rollen, Benutzerbindung, Audience, Sendernachweis oder Scope ab. Die Berechtigung folgt aus einer festen Client-Zuordnung. |
| Eigene Zähler | Für den Adapter ist `MeterReporter` erforderlich. Reale Freischaltung und D+1-Wirkung sind offen. |
| Ausgehende Partner | Getrennte Bearer- bzw. API-Schlüssel für AIT-Prognose und IMC gemäß vorliegenden Verträgen. Lokal verwendet der Simulator temporäre Schlüssel. |

**Restrisiko bei AIT** · Die echte Signatur belegt den ausstellenden Dienst und die Client-ID. Ohne `aud` und `cnf` kann die API weder den vorgesehenen Empfänger noch den aktuellen Inhaber kryptografisch nachweisen. Ein erlangtes Bearer-Token ist bis zum Ablauf wiederverwendbar. Die FH verlangt Pflichtrollen für Dienstidentitäten. Ob sie die Client-Zuordnung als gleichwertig anerkennt, ist offen. Die direkte Benutzer-API und OIDC haben eigene Audience-Prüfungen. [FH-Auftrag](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#security-worauf-ihr-achten-sollt)

## STRIDE-Bedrohungsmodell v1

Die Priorität gibt an, in welcher Reihenfolge EG-AA den jeweiligen Schutz überprüfen sollte. Die Einträge sind mögliche Risiken. Der Nachweis nennt vorhandene Tests oder die noch ausstehende Prüfung.

| STRIDE | Risiko am Datenfluss | Schutz im aktuellen Stand | Nächster Nachweis |
|---|---|---|---|
| **S · Identitätsvortäuschung** | Eine Anfrage wird dem falschen Benutzer, Dienst oder Mandanten zugerechnet. | Signatur- und Claimprüfung für Benutzer. AIT prüft Diensttoken, Mandant und exakte Client-ID. | Hoch · Abweisung ungültiger und fremder Testidentitäten ist lokal belegt. Echtes Importer-Token an AIT abgewiesen. Freigegebenen Fremdmandanten- und Mitgliedstest ergänzen. [Token-Tests](../backend/test_oidc_api.py) |
| **T · Manipulation** | Ein abweichender Prognoseauftrag oder falsches Handelsgeschäft verfälscht Bilanz oder Abrechnung. | EG-AA prüft Auftrags-ID, EG, Liefertag, Stichtag D−2 und die Zuordnung von Geschäften zur eigenen Position. Beträge werden vor der centgenauen Aufteilung geprüft. | Hoch · Lokale Vertragstests decken abweichende Antworten ab. Die Prüfung mit den bestätigten FH-Partnern steht aus. [Partner-Tests](../backend/test_partner.py) · [Abschlusstests](../backend/test_imc_abschluss.py) |
| **R · Abstreitbarkeit** | Eine freigegebene Aktion oder Änderung lässt sich später keiner Person und keinem Auftrag zuordnen. | Importlauf-ID, Prognose-ID und Markt-Positions-ID liefern fachliche Bezugspunkte. Importläufe werden in PostgreSQL erfasst. | Mittel · Für privilegierte Aktionen und abgewiesene Zugriffe die Zuordnung über Identität, Zeitpunkt, Aktion und Ergebnis in Dash0 festlegen und nachweisen. |
| **I · Offenlegung** | Individuelle Werte gelangen an andere Mitglieder, Partner oder in Betriebsprotokolle. | Serverseitige Zählpunktzuordnung. AIT-Route liefert EG-Aggregate. Fehlende Berechtigungen für Gesamtansichten und Einzelobjekte werden lokal abgewiesen. | Hoch · Auf FH Benutzer-, Partner- und Protokollzugriffe überprüfen. Sicherungen und Aufbewahrung in die Datenklassifikation aufnehmen. [AIT-Tests](../backend/test_ait_tagessummen.py) · [Benutzer-API-Tests](../backend/test_benutzer_api.py) |
| **D · Dienstverweigerung** | Datenquelle, Partner oder Datenbank antworten zu spät oder fallen aus. | Client-Timeouts, maximal 31 Tage intern bzw. 731 Tage für AIT je Abruf, Importprotokoll und definierte Fehlerzustände. Beim geprüften DB-Ausfall bleibt der Prozess erreichbar. | Mittel · Der separate Qualitätsstream prüft die Datumsreihenfolge und hat aktuell keine feste Höchstzahl an Tagen. Sinnvolle Bereichsgrenze und Überwachung abstimmen. Wiederanlauf und Importstatus in der Zielumgebung prüfen. [Ausfallnachweis](betrieb.md#postgresql-ausfall-prüfen) |
| **E · Rechteausweitung** | Ein Mitglied erreicht eine Adminfunktion oder der lokale Entwicklungszugang ist im FH-Betrieb aktiv. | Gesamt-API prüft die Adminrolle im Backend. FH-Manifeste deaktivieren Demo- und Partner-Testmodus. | Hoch · Mit FH-Rollen den Zugriff auf Übersicht, Abrechnung, Nachimport und Prognose prüfen. Beide Testschalter im FH-Deployment geprüft. [Dashboard-Tests](../backend/test_dashboard.py) |

## OWASP-ASVS-Prüfplan

Die [Level-1-Matrix](asvs-level-1.md) ordnet alle 70 Anforderungen der Version 5.0.0 dem Projekt zu. Sie nennt die Nachweise aus Code und Tests, Abweichungen sowie offene Aufgaben für EG-AA und den FH-Identitätsdienst. Die konkreten Prüfungen für den nächsten Durchgang stehen am [Ende der Matrix](asvs-level-1.md#nächste-prüfungen).

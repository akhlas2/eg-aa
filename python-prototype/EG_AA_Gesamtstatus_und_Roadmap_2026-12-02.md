# EG-AA – Gesamtstatus, Nachweise und Roadmap

**Stand:** 02.12.2026 · **Projekt:** Verteilte Systeme & Cloud-Technologien, FH Salzburg, WS 2026/27  
**Statusart:** Interne Arbeits- und Prüfzusammenfassung, **keine formale FH-Abnahme**  
**Arbeitsverzeichnis:** `~/projekte/eg-aa/` · **GitHub:** `https://github.com/akhlas2/eg-aa`

> **Kurzfazit:** Die technische Grundlage funktioniert: lokales Kubernetes-Labor, FH-Referenzdienst im FH-Cluster, OctoMesh-Datenabruf, eigene FastAPI-Datenverarbeitung, Prüfung von 36 Messdaten-Ankern, historische Ist-Tagesbilanz und lokales Dashboard. Die entscheidenden offenen Teile sind **OIDC-Benutzeranmeldung + wirksam durchgesetzte RBAC-Rechte**, ein eigenes Cloud-Deployment, der **AIT-/IMC-Integrationsvertrag**, Prognose/Handel, Mitgliederabrechnung und Betriebs-/Abnahmenachweise.

## 1. Wie diese Übersicht zu lesen ist

- **BESTANDEN / NACHGEWIESEN:** Ein konkreter Test oder eine Ausgabe liegt aus dem bisherigen Arbeitsverlauf vor.
- **VORHANDEN / TEILWEISE:** Code oder Dokumentation existiert; die produktive Integration ist noch nicht nachgewiesen.
- **OFFEN:** Fehlende Implementierung, Prüfung oder verbindliche Abstimmung.
- **ABHÄNGIG:** Wir benötigen Daten, Freigaben oder Schnittstellen eines anderen Teams.
- **NICHT GLEICHSETZEN:** Ein grüner Unit-Test ist keine FH-Meilensteinabnahme. Eine lokal funktionierende API ist noch keine eigene Anwendung im FH-Cluster.

**Quelle für diese Fassung:** Bisherige Gespräche, ausgeführte Terminaltests und die hier verfügbaren Fassungen von `VSYS_Team_AA_Projektuebersicht.md`, `VSYS_Team_AA_Technische_Dokumentation.md` sowie `EG_AA_Wiederholungs_und_Pruefplan.md`. Die Versionen der ersten beiden Dokumente sind vom **19.11.2026**. Ob diese Dateien exakt den aktuellen WSL-Versionen entsprechen, muss vor einer Bearbeitung im Repository geprüft werden.

## 2. Zwei Repositories und drei Umgebungen – unbedingt unterscheiden

| Gegenstand | Ort / Identität | Zweck | Stand |
|---|---|---|---|
| FH-Lehrrepository | `~/projekte/vsct-lab-studierende/` | Lehrbeispiele, Übungen, Referenzdienst | Übungen erfolgreich bearbeitet |
| **Eigenes Projekt** | `~/projekte/eg-aa/` | EG-AA-Fachlogik, Dashboard, Authentifizierung, Tests | Lokal funktionsfähig, weiterer Ausbau offen |
| Lokales Kubernetes | kind-Cluster `vsct`, Kontext `kind-vsct`, Namespace `grp-uebung` | Kubernetes-Labor und gefahrlose Fehlerübungen | Erprobt |
| FH-Cloud | kubeconfig `~/.kube/cloud-lab`, Namespace `grp-eg-aa` | Gemeinsames FH-Labor | FH-**Referenzdienst** läuft |
| OctoMesh | Mandant `eg-aa` | Zählpunkte, Anker, historische Messdaten | Aus lokalen/Cluster-Diensten erfolgreich gelesen |

**Wichtig:** Im FH-Cluster läuft nach dem letzten belegten Stand der FH-Beispieldienst `tagessummen`; ein Deployment unserer **gesamten eigenen** EG-AA-FastAPI-Anwendung ist damit nicht bewiesen.

## 3. Was wir bisher erledigt haben – chronologisch

### 3.1 Grundlagen, Labor, Kubernetes

- FH-Aufgaben, fachliche Energiegemeinschaft und Rollen der Teams EG, INFRA, AIT und IMC besprochen.
- Kind-Cluster `vsct` mit drei Nodes und Namespace `grp-uebung` eingerichtet.
- ResourceQuota, ConfigMap, Secret, Deployment (zwei Replikas), ClusterIP-Service und Health-/Readiness-Endpunkte erfolgreich getestet.
- Echte Register-Tagessummen über OctoMesh abgefragt; 200 mit gültigem API-Key und 401 ohne gültigen Key nachvollzogen.
- Kubernetes-Verhalten praktisch getestet: Selbstheilung, mehrere Replikas, Worker-Ausfall und Wiederherstellung, ResourceQuota-Verletzung, fehlerhaftes Container-Update und Rollback, Readiness-Ausfall mit ungültigem Secret und Wiederherstellung.
- Lokalen kind-Cluster nicht absichtlich gelöscht. Destruktive Tests nur lokal durchführen, nie ungeprüft im FH-Cluster.

### 3.2 FH-Cluster und Referenzdienst

- Zugriff mit separater kubeconfig und eingeschränktem Namespace `grp-eg-aa` hergestellt.
- FH-Referenzimage `ghcr.io/fhgerald/tagessummen:1.0` mit ConfigMap, Secret, Deployment, Service und SecurityContext betrieben.
- Pod und Service per `kubectl port-forward` getestet; `/healthz`, `/readyz` und echte Tagessummen funktionierten.
- Ingress `eg-aa-tagessummen.machasing.com` angelegt. **Später als im alten Bericht:** externer `GET https://eg-aa-tagessummen.machasing.com/healthz` lieferte HTTP/2 **200**. Die ältere Aussage „DNS/HTTPS offen“ darf daher nicht unverändert als aktueller Stand stehen. Der erfolgreiche Health-GET ist **kein Beweis**, dass sämtliche Endpunkte oder der gesamte EG-AA-Dienst öffentlich produktionsbereit sind.
- Ein `curl -I` ergab 405, weil der Dienst HEAD nicht unterstützt; das widerlegt den erfolgreichen GET nicht.

### 3.3 Eigene EG-AA-Anwendung (`~/projekte/eg-aa/`)

**Bekannte Bestandteile:**

| Datei / Komponente | Bisherige Funktion | Status |
|---|---|---|
| `backend/main.py` | FastAPI-Endpunkte, Tagessummen, Ist-Tagesbilanz, Datenqualität und Dashboard-API | Lokal erfolgreich getestet |
| `backend/octomesh_client.py` | Messdaten/Zeiten über OctoMesh beziehen | Im Datenqualitätspfad erprobt |
| `backend/tagessummen_client.py` | FH-Tagessummen-Dienst als abhängige API ansprechen | Lokal über Port-Forward erfolgreich |
| `backend/data_quality.py`, `backend/eg_data_quality.py` | Vollständigkeits-/Zeitstempelprüfungen | 36/36 Anker für Testtag vollständig |
| `backend/tagesbilanz.py` | Historische Ist-Tagesbilanz aus OBIS-Summen berechnen | Erfolgreich getestet |
| `backend/auth.py` | Technische `X-API-Key`-Authentifizierung | 4 Tests bestanden |
| `backend/permissions.py` | Rollen `admin`, `mitglied`; Zählpunkt- und Gesamtansichtsrechte | 5 Tests bestanden |
| `frontend/index.html` | Dashboard-Oberfläche | Lokal echte Daten dargestellt |
| `backend/test_*.py` | Automatisierte Tests | Gesamtlauf zuletzt: **26 passed** |

**Lokaler bewährter Datenpfad:**

```mermaid
flowchart LR
    B[Browser / lokaler Testclient] --> A[Eigene FastAPI EG-AA\nlocalhost:8000]
    A --> Q[Qualitätsprüfung\n36 Messdaten-Anker]
    Q --> O[OctoMesh eg-aa\nGraphQL]
    A --> T[FH-Referenzdienst tagessummen\nvia localhost:8082 Port-Forward]
    T --> O
    A --> C[Ist-Tagesbilanz]
    C --> D[Dashboard-API und HTML]
```

**Hinweise zum Diagramm:** Dies ist die **lokal getestete** Struktur, keine behauptete produktive FH-Deployment-Architektur. Der Port-Forward ist eine Entwicklungs-/Testverbindung, keine Zielarchitektur für den Dauerbetrieb.

### 3.4 Fachlicher Testtag: 24.10.2026

| Kennzahl | Bestätigter Wert |
|---|---:|
| Anzahl Zählpunkte | **16** |
| Messdaten-Anker | **36** |
| Vollständige Anker | **36/36** |
| Fehlerhafte/unvollständige Anker | **0/0** |
| Verbrauch `G.01` | **1.438,391 kWh** |
| Eigendeckung `G.03` | **816,124 kWh** |
| Überschuss `P.01T` | **146,002 kWh** |
| Fehlmenge = Verbrauch − Eigendeckung | **622,267 kWh** |
| Netto = Überschuss − Fehlmenge | **−476,265 kWh** |
| Position | **DEMAND**, Menge **476,265 kWh** |

Nachweise aus dem Terminal:

- `GET /eg/tagessummen?datum=2026-10-24` → **HTTP 200**, echte FH-Tagessummen.
- `GET /eg/tagesbilanz?datum=2026-10-24` → **HTTP 200**, Ergebnis oben, Qualität 36/36.
- `GET /dashboard/api/uebersicht?datum=2026-10-24` → erst absichtlich **404** ohne Entwicklungsmodus, danach **HTTP 200** bei `DASHBOARD_DEV_MODE=1` und lokalem Zugriff.
- Dashboard im Browser erfolgreich dargestellt; Screenshot und Terminal zeigen teils **verschiedene ausgewählte Tage**. Werte daher nur mit demselben Datum vergleichen.

**Fachliche Abgrenzung:** Dies ist eine **Ist-Bilanz für einen historischen Liefertag**, **keine D−1-Prognose**, kein an IMC eingereichtes Angebot und keine Mitgliederabrechnung.

### 3.5 Tests, Authentifizierung, Rollen

- Automatisierter Gesamtlauf: `PYTHONPATH=backend python3 -m pytest backend/ -q` → **26 bestanden**, zum damaligen Testzeitpunkt.
- RBAC-Unit-Tests: `backend/test_permissions.py` → **5/5 bestanden**:
  - Admin sieht Gesamtübersicht und alle Zählpunkte.
  - Mitglied sieht eigenen, nicht aber fremden Zählpunkt; keine Gesamtübersicht.
- API-Key-Tests: `backend/test_auth.py` → **4/4 bestanden** (gültig/falsch/fehlend/fehlende Serverkonfiguration).
- `auth.py` authentifiziert einen **technischen Dienst**, keinen Menschen; Rückgabewert z. B. `eg-aa-service`.
- `permissions.py` enthält geprüfte **Berechtigungsfunktionen**, aber die geschützten FastAPI-Endpunkte verwenden derzeit überwiegend API-Key-Prüfungen statt echter benutzerbezogener RBAC-Durchsetzung.
- Im Backend keine erkennbare OIDC/JWKS/JWT-Implementierung gefunden (Code-Suche).
- Lokale `.env` enthält technische Client-/API-Schlüssel, aber keine erkennbare Benutzer-OIDC-Konfiguration.
- Git-Schutz überprüft: `.gitignore:14:.env`; zusätzlich `git ls-files --error-unmatch .env` bestätigt, dass `.env` **aktuell nicht getrackt** wird. Historische Leaks sind dadurch nicht ausgeschlossen.
- **Dashboard-Sicherheitsgrenze:** `DASHBOARD_DEV_MODE=1` erlaubt auf localhost die lokale Test-API. Nicht als Produktivlösung benutzen. `/dashboard` liefert HTML ohne Benutzerlogin; fachliche Daten müssen serverseitig kontrolliert freigegeben werden.

### 3.6 Dokumentation und Architektur

- C4-Darstellungen Level 1, Level 2 und Level 3 wurden im Projektverlauf erstellt/überarbeitet; **Ist-/Soll-Abgleich** der Pfeile steht noch aus.
- Eine technische Dokumentation und eine Projektübersicht sind vorhanden, aber beide bekannten Fassungen stammen vom **19.11.2026** und beschreiben mehrere inzwischen überholte Sachstände.
- Ein ausführlicher Wiederholungs- und Prüfplan (`EG_AA_Wiederholungs_und_Pruefplan.md`, Stand 02.12.) existiert und soll **weiterhin** für schrittweise Prüfungen dienen.
- Die vorliegende Datei ist **Gesamtstatus/Roadmap**, nicht Ersatz für Detaildokumentation oder Prüfplan.

## 4. Aktueller Stand – Übersicht nach Arbeitssträngen

| Bereich | Status | Was genau nachgewiesen ist / was noch fehlt |
|---|---|---|
| FH-Kubernetes-Übungen | **BESTANDEN** | Laborübungen lokal inkl. Fehler/Recovery |
| FH-Referenzdienst im Cluster | **BESTANDEN** | Tagessummen, Health/Readiness, Ingress-Health-GET |
| Eigener EG-AA-Dienst lokal | **BESTANDEN** | FastAPI, Datenfluss, Tagessummen, Ist-Bilanz, Dashboard |
| Datenqualität | **BESTANDEN für 24.10.** | 36/36 vollständige Anker; Randfälle anderer Tage offen |
| API-Key (Service) | **BESTANDEN** | 4 Tests; keine Benutzeridentität |
| RBAC-Grundmodell | **BESTANDEN** | 5 isolierte Berechtigungstests |
| OIDC-Benutzeranmeldung | **OFFEN / ABHÄNGIG** | OIDC-Clientkonfiguration, Tokenvalidierung, Loginfluss |
| API-RBAC durchgesetzt | **OFFEN** | Benutzerkontext, Rollen-/Zählpunktzuordnung, 401/403 |
| Eigenes EG-AA-Cloud-Deployment | **OFFEN** | Eigenes Image/Manifeste/Ingress/Secret-Konzept/Prüfung |
| AIT-Prognoseintegration | **OFFEN / ABHÄNGIG** | Vereinbarten Vertrag konsumieren; Prognose != Ist |
| IMC-Handelsintegration | **OFFEN / ABHÄNGIG** | Freigegebene Vertragsversion, Markt-/Positionsablauf |
| Mitgliederabrechnung | **OFFEN** | Mitgliedszuordnung, Preise/Regeln, Ist + Marktergebnis |
| Persistenz, Betriebsfähigkeit, Observability | **OFFEN / TEILWEISE** | Datenbank, dash0, Logs/Metriken/Traces, CI/CD |
| End-to-End-/FH-Abnahme | **OFFEN** | EG → AIT → IMC → Abrechnung/Dashboard, Freigaben |

## 5. Was fehlt uns von anderen Teams – und was können wir trotzdem tun?

| Abhängigkeit | Benötigte Klärung | Unabhängig davon jetzt sinnvoll |
|---|---|---|
| **INFRA / OctoMesh Identity** | OIDC-Issuer, Discovery-/JWKS-Endpunkt, erlaubte Client-ID, Redirect-URIs, Rollen-/Tenant-Claims, Token-Audience; Benutzer-/Dienst-Login-Regeln | Authentifizierungsarchitektur sauber entwerfen; RBAC-FastAPI-Abhängigkeiten mit **Mock-Benutzern in Tests** prüfen, nie Mock-Login in produktive Endpunkte übernehmen |
| **INFRA / Kubernetes / dash0** | Vorgesehene Deployment-Vorlagen, Registry/Ingress/DNS, Datenbank, Dashboard-/Observability-Anbindung, Secret-/CI-Konventionen | Dockerfile prüfen, **nicht geheime** YAML-Manifeste vorbereiten, Ressourcen/SecurityContext/Healthchecks testen |
| **AIT** | Abgenommene Prognose-API/Anmeldeweise und Datenvertrag; Versions- und Zeitregeln | Client-Adapter, Kontrakttests und lokale Mock-AIT-Antworten entwickeln; Tagessummen-Aggregation/Qualitätsregeln dokumentieren |
| **IMC** | Freigegebene Version des Handel-OpenAPI-Vertrags, Authentifizierung, Testmarkt/Kontakte | Client-Adapter, Idempotenz, Wiederholungen und Fehlerfälle **gegen Mock** testen; historische Ist-Position nicht ungeprüft als Handelsposition senden |
| **OctoMesh-Fachstammdaten** | Zuordnung Mitglieder ↔ Zählpunkte, nötige Berechtigungen/Datenquellen | Datenmodell, Rollenmatrix und konfigurierbare Zuordnungslogik entwerfen; keine Mitglieder hartcodieren |
| **Lehrende / Security-Board** | Vorgesehene Abnahmekriterien, Terminvorgaben, Rollenvereinbarung | Nachweise und Statusmatrix aufbereiten; technische Tests strikt von offizieller Abnahme trennen |

**Bekannte Vertragshinweise aus bisherigen Unterlagen (vor Integration erneut verifizieren):**

- AIT: asynchron `POST /v1/forecasts` mit `requestId`, `communityId`, `deliveryDay`; Ergebnis via `GET /v1/forecasts/{requestId}`; die D−2-/D−1-Zeitgrenze ist zu beachten. Prognose-Netto-Berechnung muss mit den vereinbarten OBIS-Definitionen konsistent sein.
- IMC: Im Umlauf waren Drafts (u. a. OpenAPI **0.3.1**) und eine Rückmeldung zu **0.2**. **Keine dieser Versionen ohne Freigabekontrolle als endgültig verbindlich behandeln.** Position je Liefertag, Idempotenzschlüssel, Marktschluss und Authentifizierung beachten.

## 6. Priorisierte Roadmap – nächster sinnvolle Arbeitsweg

### P0 – Ohne externe Abhängigkeit, sofort bearbeitbar

- [ ] **Dokumentation synchronisieren:** Bestehende MD-Fassungen anhand aktueller Dateien und Nachweise überarbeiten, keine historische Terminal-Dokumentation löschen.
- [ ] **Sicherheitsinventar/Threat Model** aus Datenflüssen ableiten: Benutzer ↔ API, Service ↔ Service, Datenzugriffe.
- [ ] **OIDC-Integrationspunkte entwerfen**: gültigen Token verifizieren (Issuer, Audience, Signatur, Ablauf, JWKS), daraus Benutzeridentität ableiten, sichere Rollen-/Zählpunktzuordnung.
- [ ] **RBAC an Endpunktgrenzen testen** mit lokalen Mock-Identitäten; 401 ohne Anmeldung, 403 ohne Recht, 200 mit Recht; fremde Zählpunkte und Gesamtübersicht.
- [ ] **Bestehende API sauber trennen:** technische Service-Routen vs. Benutzer-/Dashboard-Routen; keine produktive Benutzersicht über statischen API-Key.
- [ ] **Nicht geheime Deployment-Manifeste** für das **eigene** EG-AA-Backend vorbereiten, zunächst nur Review/Test.
- [ ] **Ausnahmefälle Datenqualität** prüfen: unvollständiger Tag, falsche/duplizierte Zeitstempel, Zeitumstellung, OctoMesh-Ausfall.
- [ ] **AIT-/IMC-Client-Adapter als getrennte Module** mit Tests gegen Mock-Antworten vorbereiten, ohne reale Bestellungen auszulösen.

### P1 – Sobald INFRA-/OIDC-Zugangsdaten spezifiziert sind

- [ ] OIDC-Authorization-Code-Flow mit PKCE für menschliche Benutzer (passend zur freigegebenen FH-Architektur).
- [ ] JWT-/OIDC-Validierung und Benutzerkontext im Backend integrieren.
- [ ] Server-seitiges RBAC in relevanten Endpunkten nachweisen; Admin/Member-Isolation und fremde Tenant-Identität negativ testen.
- [ ] Dashboard nach Benutzerlogin mit zulässigen Daten versorgen; lokalen Entwicklungsmodus nicht für Cloud verwenden.
- [ ] Eigenes EG-AA-Image bauen, im dafür vorgesehenen Registry-/Kubernetes-Prozess deployen, Health/Readiness und Zugriff testen.

### P2 – Sobald AIT und IMC verbindliche Integration bereitstellen

- [ ] EG-Datenvertrag mit AIT prüfen; Tagessummen/Tagesprofile in der vertraglich freigegebenen Form liefern.
- [ ] D−1-Prognose je Liefertag korrekt abrufen, Status/Fehler/Modellversion verarbeiten.
- [ ] **Aus Prognose** Tageshandelsposition berechnen, nicht historische Ist-Bilanz dafür missbrauchen.
- [ ] IMC-Positionen für offenen Markt mit gültiger Authentifizierung/Idempotenz übermitteln; Quittierung/Fehler verarbeiten.
- [ ] Handelsergebnis und Ist-Daten für Mitgliederabrechnung verwenden; Nachmeldungen und Abweichungen behandeln.

### P3 – Abschluss und FH-Abnahme

- [ ] Datenbank/Persistenz und nachvollziehbare Audit-Historie.
- [ ] Dash0/Observability, CI/CD, Cloud-Fehlerfälle und Betriebsdokumentation.
- [ ] Testtage (Sommer/Winter), Randfälle, Sicherheit, Zählpunkt-Datenschutz, End-to-End-Demo.
- [ ] Abnahme-/Konformitätsnachweise je FH-Meilenstein und nach freigegebenen Teamverträgen einreichen.

## 7. Meilenstein-Sicht (konservativ)

| Meilenstein | Konservativer Stand | Grund |
|---|---|---|
| M0 / Orientierung | **Weitgehend bearbeitet** | Grundlagen und Systemgrenzen verstanden; formale Nachweise ggf. ergänzen |
| M1 / Plattform, Anmeldung, Rollen, Verträge | **TEILWEISE** | FH-Referenz läuft; eigene OIDC-Anmeldung, eigenes Cloud-Deployment und Vertragsfreigaben fehlen |
| M2 / Daten für AIT, Datenqualität, Rollen | **TEILWEISE** | Tageswerte/Qualität lokal bewiesen; produktive rollenbasierte AIT-Schnittstelle und Konformitäts-/Integrationstest offen |
| M3 / Prognose, Handel, Grundabrechnung | **OFFEN** | Keine durchgängige bestätigte Integration |
| M4 / Markt-/Mitgliederabrechnung, Audit | **OFFEN** | Keine nachgewiesene vollständige Abrechnung |
| M5 / Abschlussdemo und Betrieb | **OFFEN** | E2E-Abnahme, Monitoring und Abschlussnachweise fehlen |

*Die genaue Meilensteinzählung und Freigabe müssen mit der jeweils aktuellen offiziellen FH-Aufgabenstellung abgeglichen werden.*

## 8. Dokumentationspflege – nicht löschen, gezielt aktualisieren

### 8.1 Aktuell bekannte Markdown-Dateien in `~/projekte/eg-aa`

| Datei | Zweck | Empfehlung |
|---|---|---|
| `README.md` | Einstieg ins Repository | Nach Lesen aktualisieren: Schnellstart, Architektur, aktueller Stand, Links |
| `VSYS_Team_AA_Projektuebersicht.md` | Kurze Fach-/Managementübersicht | Statusmatrix und nächste Schritte **aktualisieren** |
| `VSYS_Team_AA_Technische_Dokumentation.md` | Ausführliche technische Nachweise | **Historische Abschnitte behalten**, neue Abschnitte/Testnachweise ergänzen; veraltete aktuelle Zusammenfassung aktualisieren |
| `GITHUB_UPLOAD.md` | Upload-/Git-Vorgehensweise | Nur nach Einsicht ändern, wenn die Schritte nicht mehr zutreffen |
| `EG_AA_Wiederholungs_und_Pruefplan.md` | Separater übergreifender Prüfleitfaden, hier als Vorlage verfügbar | Prüfstatus mit konkreten Nachweisen fortschreiben |
| `EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md` | **Diese neue Datei** | Querschnittlicher Ist-/Offen-/Abhängig-Stand; später ins Repo übernehmen |

### 8.2 Konkrete Stellen in der Fassung vom 19.11.2026

**`VSYS_Team_AA_Projektuebersicht.md`:**

- **Kopf / Status:** 19.11.-Stand durch datierte neue Statusaussage ergänzen.
- **§2 Datenflussdiagramm:** Eigene lokale EG-AA-FastAPI (8000) ergänzen und FH-Referenzdienst klar separat kennzeichnen. AIT/IMC als geplant markieren.
- **§3 Statusmatrix:** Ingress-HTTPS-Gesundheitstest **200** ergänzen; eigenes lokales Dashboard, Bilanz, 16 Zählpunkte/36 Anker, 26 Tests und RBAC-Teilstand ergänzen.
- **§4 Pfade:** Eigenes Repo `~/projekte/eg-aa` aufnehmen; lokalen Port-Forward `8082` vom alten FH-Referenztest `8081` unterscheiden.
- **§5 nächste Schritte:** OIDC/RBAC, eigene Cloud-App, AIT-/IMC-Integration und Abrechnung neu priorisieren.

**`VSYS_Team_AA_Technische_Dokumentation.md`:**

- **Kopf / §1–§2 / Systemdiagramm:** Ist- und Planarchitektur auf Stand 02.12. trennen.
- **§8–§10:** Damalige DNS-/TLS-Fehler **als historischen Fehlerbericht behalten**; danach einen datierten Nachtrag „Ingress-Health-GET HTTP/2 200“ anfügen. Nicht so umschreiben, als seien frühere Fehlermeldungen nie aufgetreten.
- **§11 Statusmatrix und priorisierte Schritte:** Eigene lokale API und Dashboard, vollständige Datenqualität, Ist-Bilanz, Auth-/RBAC-Tests und verbleibende Security-Lücken aktualisieren.
- **Neuen Abschnitt anfügen:** „Eigene EG-AA-App: Architektur, Endpunkte, Testnachweise vom 02.12., Entwicklungsmodus und Sicherheitsgrenzen“.
- **§12 Betrieb/Reproduzierbarkeit:** Testbefehle und getrennte Terminalrollen nachtragen, niemals reale Geheimnisse aufnehmen.

**Noch nicht inhaltlich verglichen:** `README.md` und `GITHUB_UPLOAD.md` liegen nach der Terminalausgabe im WSL-Repo, wurden hier aber nicht in ihrer **aktuellen WSL-Fassung** gelesen. Deshalb keine erfundenen Zeilen-/Abschnittsänderungen.

### 8.3 Sichere Reihenfolge zum Aktualisieren

1. Zunächst **neue Statusdatei** ablegen; bestehende Dokumente **nicht löschen**.
2. Aktuelle Originaldateien in VS Code lesen und mit dieser Übersicht vergleichen.
3. Je Datei nur betroffene Absätze, Statusmatrizen und Diagramme anpassen; historische Nachweise behalten.
4. Änderungen mit `git diff -- <datei>` prüfen.
5. Technische Tests bei Codeänderungen wiederholen; reine Doku-Änderungen entsprechend kennzeichnen.
6. Erst nach Review **bewusst** committen; kein automatischer Push.

## 9. Letzter bekannter Git-Arbeitsstand

Aus `git status --short` am 02.12.2026:

```text
 M backend/main.py
 M backend/permissions.py
 M backend/tagessummen_client.py
 M frontend/index.html
?? backend/tagesbilanz.py
?? backend/test_tagesbilanz.py
?? backend/test_tagesbilanz_api.py
```

- Diese sieben Einträge bezeichnen **vier geänderte und drei bislang ungetrackte** Dateien.
- **Nicht** mit `git restore`, `git clean`, Reset oder pauschalem Überschreiben arbeiten; Änderungen zuerst verstehen.
- `.env` ist ignoriert und laut zusätzlichem Git-Test nicht getrackt.
- Letzter früher genannter Commit `9964974` (Stand 21.11.); der **aktuelle** Commit wurde in dieser Prüfrunde nicht erneut ausgelesen.
- Neues Dokument lokal ablegen, dann Status/Diff prüfen. **Kein Git-Push ohne ausdrückliche Entscheidung.**

## 10. Konkreter nächster Schritt beim Fortsetzen

**Als Erstes:** Die aktuelle Fassung von `README.md` und den anderen vorhandenen MD-Dokumenten in VS Code vergleichen, damit ein sicheres Dokumentationsupdate möglich ist. Anschließend den Fortschritt im Prüfplan erfassen. Parallel die **Anfrage an INFRA zu OIDC** vorbereiten; während der Antwortzeit können serverseitige RBAC-Testfälle und saubere Service-/Benutzerschnittstellen konzipiert werden.

**Arbeitsregel für kommende Chats:** Ein kleiner Schritt nach dem anderen: Anforderung → vorhandener Code → ein Test/lesender Befehl → Ergebnis → Status festhalten → nächster Schritt. Keine unnötige Neuentwicklung funktionierender Komponenten.

---

**Sicherheitsnotiz:** Diese Datei enthält absichtlich **keine API-Keys, Passwörter, OAuth-Tokens, Client-Secrets oder private kubeconfig-Inhalte**. Keine tatsächlichen Handels- oder Cloud-Änderungen durch Dokumentation allein auslösen.

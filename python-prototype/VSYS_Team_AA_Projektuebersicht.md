# EG-AA – Projektübersicht

**Lehrveranstaltung:** Verteilte Systeme und Cloud-Technologien · **FH Salzburg** · **Team:** AA  
**Mandant:** `eg-aa` · **Stand:** 02.12.2026 · **Repository:** [akhlas2/eg-aa](https://github.com/akhlas2/eg-aa)

## 1. Auftrag und Zusammenarbeit

Die Energiegemeinschaft (EG) verarbeitet historische 15-Minuten-Messdaten, prüft deren Qualität und stellt daraus verwertbare Tagesprofile bzw. Tagessummen bereit. Darauf aufbauend sind Tagespositionen, Prognoseintegration, Handel und Mitgliederabrechnung vorgesehen.

| Beteiligte | Verantwortung / Schnittstelle |
|---|---|
| **EG-AA** | Zählpunkte und Datenqualität, geschützte EG-APIs, Tagesposition, spätere Mitgliederabrechnung |
| **OctoMesh** | Mandant `eg-aa`, Messdaten, Stammdaten und GraphQL-Zugriff |
| **AIT** | Prognose-Dienst; OpenAPI-Vertrag v1.0 vom 27.11. liegt vor, technische Einbindung und Konformitätsprüfung offen |
| **IMC** | Handelsplattform; OpenAPI-Entwurf v0.3.1 liegt vor, Freigabe und Integration offen |
| **INFRA** | FH-Kubernetes, DNS/Ingress und gemeinsame Infrastruktur |

**Wichtig:** Der Tagessummen-Dienst aus den Lehrbeispielen ist eine **technische Referenz**, noch kein vereinbarter AIT/M2-Datenvertrag.

## 2. Architektur und Umgebungen

**Drei klar getrennte Betriebsbereiche:** eigenes EG-AA-Backend (lokal), FH-Referenzdienst `tagessummen` (im FH-Cluster) und historische lokale kind-Übungsumgebung. **Nur der Referenzdienst, nicht das eigene EG-AA-Fachbackend, ist bisher im FH-Cluster nachgewiesen.**

```mermaid
flowchart LR
    B[Browser /dashboard] --> F[EG-AA FastAPI lokal :8000]
    F --> Q[Datenqualität / 36 Anker]
    F --> R[Ist-Tagesbilanz]
    F --> C[tagessummen_client.py]
    C -->|Port-Forward 127.0.0.1:8082| S[FH-Referenzdienst tagessummen
grp-eg-aa]
    S --> O[OctoMesh eg-aa]
    Q --> O
    I[HTTPS Ingress
eg-aa-tagessummen.machasing.com] --> S
    A[AIT Prognose] -.->|Integration offen| F
    M[IMC Handel] -.->|Integration offen| F
    ID[OctoMesh Identity] -.->|OIDC noch offen| F
```

- **Eigene Anwendung lokal:** `~/projekte/eg-aa`, FastAPI auf `127.0.0.1:8000`; `/dashboard` stellt die Oberfläche bereit. Im explizit aktivierten **lokalen** Modus `DASHBOARD_DEV_MODE=1` verarbeitet `/dashboard/api/uebersicht` echte Daten. **Kein Produktions-Login.**
- **FH-Referenz:** Cluster `cloud-lab`, Namespace `grp-eg-aa`, Deployment und Service `tagessummen`. Erfolgreicher HTTPS-GET auf `https://eg-aa-tagessummen.machasing.com/healthz`: HTTP/2 **200**. Port-Forward auf `8082:80` für die lokale EG-AA-Integration getestet.
- **Lokale Kubernetes-Übung:** kind-Kontext `kind-vsct`, Namespace `grp-uebung`; Quotas, Skalierung, Rollback, Readiness und Ausfallszenarien absolviert. Diese Umgebung nicht mit dem FH-Cluster verwechseln.
- **Namensunterschiede:** OctoMesh-Mandant `eg-aa` ≠ FH-Namespace `grp-eg-aa` ≠ lokaler Namespace `grp-uebung`.
- Der HTTPS-Test belegt die Erreichbarkeit **des Referenzdienstes zum Testzeitpunkt**, nicht einen Sicherheits-/Fachabnahmestatus oder eine öffentlich freigegebene eigene Fachanwendung.

## 3. Nachgewiesene Ergebnisse (Stand 02.12.2026)

| Bereich | Ergebnis / Nachweis | Grenze |
|---|---|---|
| Kubernetes-Lehrübungen | Quota, Self-Healing, zwei Repliken, Worker-Ausfall, Readiness-Fehler, fehlerhaftes Update und Rollback | Lokal auf kind |
| FH-Referenzdienst | Deployment, PodSecurity-Härtung, Service, Port-Forward, authentifizierte Tagessummen, HTTPS `/healthz` mit 200 | Noch nicht unser Fachbackend |
| OctoMesh-Stammdaten | **16 Zählpunkte** (12 Verbraucher, 4 PV-Anlagen), **36 Messdaten-Anker** | Testmandant `eg-aa` |
| Zeitstempelqualität | 23.10. sowie **24.10.2026**: 36/36 Anker vollständig, 0 Fehler; je 96 Intervalle | Noch keine Wert-/Einheitenplausibilität |
| Tagesbilanz | **24.10.2026:** Verbrauch 1438,391, Eigendeckung 816,124, Überschuss 146,002, Fehlmenge 622,267, **Netto −476,265 kWh (DEMAND 476,265 kWh)** | Historische Ist-Bilanz; kein tatsächlicher Handel |
| EG-AA-API | `/eg/tagessummen`, `/eg/tagesbilanz`, `/eg/datenqualitaet` und `/eg/datenqualitaet/gesamt` lokal geprüft | Primär technischer API-Key, kein Benutzer-RBAC |
| Dashboard | `/dashboard/api/uebersicht?datum=2026-10-24` mit HTTP 200 und echten Daten; Browseranzeige geprüft | **Nur** `DASHBOARD_DEV_MODE=1` und lokaler Client; nicht für FH-Produktion |
| Tests | **26 automatisierte Tests bestanden** (`PYTHONPATH=backend python -m pytest backend/ -q`), darunter RBAC **5/5**, API-Key **4/4** | Keine vollständigen OIDC-/HTTP-RBAC-E2E-Tests |
| Git | `.env` ist ignoriert und **nicht** verfolgt; mehrere lokale Code-/Dokumentationsänderungen offen | Git-Status/Commit/Push nach Einspielen erneut prüfen |

**Präzisierung:** „Vollständig“ heißt derzeit Zeitstempel-Vollständigkeit pro Anker am getesteten Tag; nicht nachgewiesen sind die fachliche Plausibilität sämtlicher Messwerte, durchgehende Verfügbarkeit, OIDC oder eine FH-Abnahme. Historische Zwischenstände bleiben in der technischen Dokumentation erhalten.

## 4. GraphQL: Was wurde gesucht und warum?

Ziel war eine **dynamische** Ermittlung der Messdaten-Anker, damit ihre IDs nicht einzeln im Python-Code stehen müssen.

| Frage | Vorgehen / Erkenntnis |
|---|---|
| Wie heißen GraphQL-Felder und Rückgabetypen? | Schema-Introspection mit `__type(...)` |
| Wie finde ich alle Messdaten-Anker? | `runtime.basicEnergyEnergyMeasurement(first: 100)` → `totalCount: 36`, keine Folgeseite |
| Zu welchem Zählpunkt gehört ein Anker? | `parent(ckTypeIds: ["EnergyCommunity/Consumer", "EnergyCommunity/Producer"])`; passende Union-Fragmente für Erzeuger/Verbraucher |
| Wie prüfe ich ein Register? | Zeitstempel aus dem Stream-Archiv pro `rtId` und lokalem Kalendertag (UTC-Grenzen, Zeitzone `Europe/Vienna`) laden |
| Wie bewerte ich Vollständigkeit? | Erwartete Intervalle **92/96/100** je nach Sommer-/Winterzeitumstellung; fehlende/doppelte/ungültige Zeitstempel getrennt zählen |

Die **tatsächlich funktionierenden GraphQL-Abfragen und ihre Ergebnisse** stehen in der [technischen Dokumentation, Kapitel 12](VSYS_Team_AA_Technische_Dokumentation.md#12-phase-g-graphql-recherche-und-messdaten-zuordnung). Hier werden sie nicht nochmals vollständig wiederholt.

## 5. Entwicklungsstand und nächste Aufgaben

### Fertig und geprüft

- Lokale Kubernetes-Lehrübungen und FH-Referenzdienst inkl. HTTPS-Health-Test.
- Dynamische GraphQL-Anker-/Zählpunktermittlung; Prüfungen der 15-Minuten-Zeitstempelreihen.
- Historische Ist-Tagesbilanz, Tagessummen und lokales Dashboard mit echten Daten.
- Technische API-Key-Prüfung, RBAC-**Entscheidungslogik** (Administrator/Mitglied), 26 bestandene automatisierte Tests.
- `.env` durch `.gitignore` ausgeschlossen und nicht von Git verfolgt.

### Offen / nächste Prioritäten

1. **Dokumentation und Versionsstand:** Diese Projektübersicht, technische Dokumentation, GitHub-Anleitung und README auf denselben Stand bringen; Änderungen und Tests prüfen; anschließend **gezielt** committen/pushen (kein Secret).
2. **Benutzeranmeldung (INFRA-Abhängigkeit):** OIDC-Client, Issuer/JWKS, Redirect-URIs, Rollenquelle und Zuordnung der Zählpunkte verbindlich klären. Keine Identitäten oder Rollen aus unvalidierten Browserdaten ableiten.
3. **Serverseitige RBAC-Integration:** Rolle und berechtigte Zählpunkte pro authentifiziertem Benutzer prüfen; 401/403/200-Tests, Zugriff auf fremde Anker verhindern. Technische Dienst-Authentifizierung davon unterscheiden.
4. **Eigenes FH-Deployment:** Build/Versionierung des eigenen FastAPI-Images; nicht geheime Kubernetes-Manifeste, SecurityContext, Secrets über autorisierte Infrastruktur, Bereitschaft und Zugriff; Deployment bisher nicht erfolgt.
5. **AIT:** OpenAPI-Prognosevertrag v1.0 vom 27.11.2026 auswerten, asynchrones POST/Polling und Konformitätstest umsetzen; keine Prognoseergebnisse bislang.
6. **IMC:** Entwurf v0.3.1 und verbindliche Freigabe prüfen; Positionen/Marktlogik und spätere Handelsabwicklung integrieren; keine Orders bislang ausgeführt.
7. **Fachliches:** Plausibilitätsregeln für Energie-/Leistungswerte und Einheiten, Nachmeldungen, Abrechnung, Performance/Pagination, Dash0/Observability und Mitgliederabrechnung.

**Unabhängig von fehlenden FH-OIDC-Angaben machbar:** Berechtigungsintegration hinter einer austauschbaren Authentifizierungs-Schnittstelle vorbereiten, Mock-basierte Negativtests ergänzen, Fachregeln prüfen und reproduzierbare nicht geheime Deployment-Manifeste entwerfen. Keinen unsicheren Fake-Login produktiv freigeben.

## 6. Arbeitsverzeichnisse und Sicherheit

| Gegenstand | Pfad / Wert |
|---|---|
| Eigenes EG-AA-Projekt | `~/projekte/eg-aa` |
| Lehr-/Referenzprojekt | `~/projekte/vsct-lab-studierende/beispiele/tagessummen` |
| Python-Umgebung | `~/projekte/eg-aa/.venv` |
| Lokaler kind-Kontext / Namespace | `kind-vsct` / `grp-uebung` |
| FH-kubeconfig / Namespace | `~/.kube/cloud-lab` / `grp-eg-aa` |
| Lokale eigene API | `http://127.0.0.1:8000` |
| Dashboard (lokal) | `http://127.0.0.1:8000/dashboard` |
| Repository | `https://github.com/akhlas2/eg-aa.git` |

**Sicherheitsregeln:** Zugangsdaten nur über geschützte Konfiguration/Umgebungsvariablen verwenden; keine Secrets oder privaten kubeconfigs committen. Kubernetes-Befehle stets mit eindeutiger Cluster-/Namespace-Angabe ausführen. Destruktive Übungen ausschließlich im lokalen kind-Cluster.

## 7. Weiterführende Dokumentation

- [Technische Dokumentation](VSYS_Team_AA_Technische_Dokumentation.md): Historische Phasen A–I, aktuelle Ergänzung in Kapitel 20, Befehle, GraphQL, Tests und Wiederanlauf.
- [Gesamtstatus und Roadmap](EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md): kompakte aktuelle Arbeits- und Abhängigkeitsliste.
- [GitHub-Anleitung](GITHUB_UPLOAD.md): sichere Prüfung von Änderungen und Aktualisierung des bestehenden Repositories.
- [Tagessummen-Referenzprojekt](https://github.com/fhgerald/vsct-lab-studierende/tree/main/beispiele/tagessummen)
- [Aufgaben der Energiegemeinschaft](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

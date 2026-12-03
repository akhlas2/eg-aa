# EG-AA – Energiegemeinschaft

Projekt im Lehrveranstaltungslabor **Verteilte Systeme und Cloud-Technologien (WS 2026/27)** an der FH Salzburg. Team **AA**, OctoMesh-Mandant `eg-aa`.

**Stand: 02.12.2026** · [Gesamtstatus und Roadmap](EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md) · [Technische Dokumentation](VSYS_Team_AA_Technische_Dokumentation.md) · [Projektübersicht](VSYS_Team_AA_Projektuebersicht.md)

## Projektziel

Messdaten einer Energiegemeinschaft abrufen, ihre Qualität prüfen und sie für Tagesbilanzen, Prognosen, Handel und spätere Mitgliederabrechnung bereitstellen. Die Umsetzung verwendet OctoMesh (GraphQL), Python/FastAPI und Kubernetes.

## Aktueller Stand

| Bereich | Nachgewiesen | Noch offen |
|---|---|---|
| **FH-Referenzdienst** | `tagessummen` im FH-Namespace `grp-eg-aa` läuft; Port-Forward und API-Key-Abrufe erfolgreich; öffentlicher HTTPS-`GET /healthz` unter `eg-aa-tagessummen.machasing.com` lieferte HTTP 200 | Vertragsabnahme bzw. weitere fachliche Integration |
| **Eigenes EG-AA-Backend** | Lokale FastAPI-Anwendung; OctoMesh-Anbindung; **16 Zählpunkte / 36 Messdaten-Anker**; Tagessummen und Ist-Tagesbilanz erfolgreich abgerufen bzw. berechnet | Eigenes Backend im FH-Cluster deployen |
| **Datenqualität** | Für den **24.10.2026**: **36/36 vollständige** Zeitstempelreihen mit jeweils 96 Viertelstunden; 0 fehlende, 0 doppelte, 0 ungültige Intervalle | Plausibilitätsprüfung von Energie-/Leistungswerten erweitern |
| **Tagesbilanz** | Für den **24.10.2026**: Verbrauch 1.438,391 kWh; Eigendeckung 816,124 kWh; Überschuss 146,002 kWh; Fehlmenge 622,267 kWh; **Netto −476,265 kWh (DEMAND)** | Weitere Tage, Fehlerfälle und fachliche Abnahme prüfen |
| **API und Sicherheit** | Technischer `X-API-Key`, 4 Authentifizierungs- und 5 RBAC-Unit-Tests erfolgreich; **26 Backend-Tests** insgesamt erfolgreich | Individuelle Anmeldung über OctoMesh Identity (OIDC), JWT-Validierung und rollenbasierte Autorisierung in HTTP-Endpunkten |
| **Dashboard** | Lokales HTML-Dashboard zeigt im ausdrücklich aktivierten `DASHBOARD_DEV_MODE=1` echte Daten aus der EG-AA-API; `GET /dashboard/api/uebersicht?datum=2026-10-24` lieferte HTTP 200 | Produktiv nutzbares Dashboard mit sicherer Anmeldung und Datenfilterung nach Rolle/Zählpunkt |
| **Fachintegration** | Datenbasis und Ist-Tagesbilanz als Vorarbeiten vorhanden; AIT- und IMC-Schnittstellenunterlagen liegen vor | AIT-Prognosen, IMC-Handel, Mitgliederabrechnung, Monitoring/Observability und Ende-zu-Ende-Tests |

**Abgrenzung:** Der **FH-Referenzdienst `tagessummen`** und das **eigene lokal getestete EG-AA-Backend** sind unterschiedliche Anwendungen. Der öffentliche HTTPS-Test betrifft den FH-Referenzdienst, **nicht** das eigene Backend. Die Dashboard-Live-Daten wurden bislang **lokal im Entwicklungsmodus** getestet. Die Datenqualitätsaussage „vollständig“ bezieht sich auf **Zeitstempel**, nicht automatisch auf die fachliche Plausibilität sämtlicher Messwerte.

## Projektstruktur (Auszug)

```text
eg-aa/
├── backend/
│   ├── main.py                  # FastAPI-Endpunkte
│   ├── auth.py                  # Technischer API-Key
│   ├── permissions.py           # Rollen-/Zählpunktregeln
│   ├── octomesh_client.py       # Zugriff auf OctoMesh
│   ├── tagessummen_client.py    # Zugriff auf FH-Tagessummen-Dienst
│   ├── data_quality.py          # Zeitstempel-Prüflogik
│   ├── eg_data_quality.py       # Prüfung aller EG-Anker
│   ├── tagesbilanz.py           # Berechnung der Ist-Tagesbilanz
│   └── test_*.py                # Automatisierte Tests
├── frontend/
│   └── index.html              # Dashboard
├── README.md
├── EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md
├── VSYS_Team_AA_Projektuebersicht.md
├── VSYS_Team_AA_Technische_Dokumentation.md
└── GITHUB_UPLOAD.md
```

## Lokal prüfen

Einmalige Einrichtung unter WSL2/Ubuntu im Projektordner:

```bash
cd ~/projekte/eg-aa
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
```

Tests aus dem Repository mit aktivierter `.venv`:

```bash
PYTHONPATH=backend python -m pytest backend/ -q
```

Zuletzt bestanden **84 Backend-Tests**.

Backend lokal starten (mit Konfiguration aus `.env`):

```bash
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Für die **ausschließlich lokale Dashboard-Entwicklung** kann der Backend-Prozess mit `DASHBOARD_DEV_MODE=1` gestartet werden. Diesen Modus **nicht** als Ersatz für die OIDC-Anmeldung in der FH-Cloud verwenden. Für die eigenen Endpunkte, die den FH-Tagessummen-Dienst aufrufen, muss dieser Dienst erreichbar sein (bei unseren Tests über einen separaten Port-Forward auf `127.0.0.1:8082`). Hinweise zum Wiederanlauf stehen in der technischen Dokumentation; die aktuellen Fortschritte sind in der Gesamtstatusdatei festgehalten.

### Dashboard und Partnerdienste lokal testen

```bash
cd ~/projekte/eg-aa
bash scripts/start-lokal.sh
```

Das Skript verwendet die bestehende PostgreSQL-Datenbank aus Docker Compose und startet FastAPI direkt in WSL. Das Dashboard ist unter `http://127.0.0.1:8000/dashboard` erreichbar. Der lokale AIT-/IMC-Testdienst läuft auf Port 8001. Der Start benötigt die vorhandene lokale Konfiguration aus `.env`, einschließlich `EG_POSTGRES_PASSWORT` und `EG_AIT_TAGESSUMMEN_KEY`.

In einem zweiten Terminal im Projektordner prüft `bash scripts/test-lokal.sh` den Zugriff auf die historischen Tagessummen, den AIT-Testauftrag und die Bestätigung durch den IMC-Testmarkt. Für den Liefertag 26.10.2026 nutzt der Test bereits importierte OctoMesh-Daten vom 24.10.2026.

### Eigenes Container-Image lokal prüfen

Der Build-Kontext ist der Repository-Stamm. Das Image enthält Backend und Dashboard. Die `.dockerignore` lässt nur die Build- und Laufzeitdateien in den Docker-Kontext.

```bash
docker build -f backend/Dockerfile -t eg-aa:local .
docker run --rm -p 127.0.0.1:18080:8080 eg-aa:local
```

In einem zweiten Terminal antworten `curl -fsS http://127.0.0.1:18080/healthz` und `curl -fsS http://127.0.0.1:18080/dashboard`. Ohne OctoMesh-Konfiguration liefert `/readyz` erwartungsgemäß HTTP 503. Das Dashboard liefert in diesem Startmodus die HTML-Oberfläche. Seine Daten-API bleibt deaktiviert.

## Dokumentation

- [Dashboard-Rundgang](docs/dashboard.md) mit Screenshots aller Menüs und einer kurzen Erklärung zu jeder Ansicht.
- [Gesamtstatus und Roadmap](EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md): Aktueller Gesamtstand, offene Arbeiten, Abhängigkeiten und Reihenfolge der nächsten Schritte.
- [Projektübersicht](VSYS_Team_AA_Projektuebersicht.md): Projektauftrag, Architektur und fachliche Übersicht; veraltete Abschnitte werden noch aktualisiert.
- [Technische Dokumentation](VSYS_Team_AA_Technische_Dokumentation.md): Implementierung, technische Übungen, Tests, Fehleranalyse und Wiederanlauf; veraltete Abschnitte werden noch aktualisiert.
- [GitHub-Anleitung](GITHUB_UPLOAD.md): Änderungen kontrollieren, committen und pushen.

## Nächste Schritte

1. Bestehende Projektübersicht und technische Dokumentation **gezielt aktualisieren**, ohne die historischen Nachweise zu löschen.
2. Verfügbare OIDC-Vorgaben und Client-Registrierung mit dem FH-Infrastrukturteam klären; parallel den bestehenden Code und die Tests für eine saubere RBAC-Integration vorbereiten.
3. Benutzeranmeldung, JWT-Prüfung, serverseitige Berechtigungen und Zugriffsschutz im Dashboard umsetzen und testen.
4. Eigenes EG-AA-Backend im FH-Kubernetes-Cluster deployen und verifizieren.
5. AIT-Prognose, IMC-Handel und Mitgliederabrechnung gemäß den jeweils freigegebenen Verträgen integrieren.

## Sicherheit

**Keine Secrets, OAuth-Tokens, privaten kubeconfigs oder echten Zugangsdaten committen.** Die Datei `.env` wird durch `.gitignore` ausgeschlossen und ist nach dem letzten Test nicht von Git verfolgt. Der technische `X-API-Key` ist **keine individuelle Benutzeranmeldung**. Das lokale Dashboard nutzt einen ausdrücklich aktivierten Entwicklungsmodus; produktiver Zugriff auf Energiedaten benötigt sichere Authentifizierung, Autorisierung und serverseitige Zählpunktfilterung.

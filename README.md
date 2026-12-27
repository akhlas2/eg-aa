# EG-AA · Energiegemeinschaft

Team AA entwickelt im Labor Verteilte Systeme und Cloud-Technologien der FH Salzburg (WS 2026/27) einen Dienst für die Energiegemeinschaft `eg-aa`. Er importiert die simulierten OctoMesh-Messdaten, prüft Lücken und Verteilung und berechnet Tagesbilanzen und Mitgliederabrechnungen. AIT erhält ausschließlich freigegebene Tagesaggregate.

## Projektstand

**27.12.2026** · [245 lokale Tests und Projektstand](docs/projektstand.md) · [Dash0-Nachweis](docs/m3-testprotokoll.md#dash0). Im [FH-Portal](https://eg-aa-portal.machasing.com/dashboard) als Admin über OctoMesh oder als Kunde mit EG-AA-Kundennummer und Passwort anmelden. [Konto anlegen und testen](docs/fh-deployment.md#kundenkonto-in-fh-testen). Das Portal, der [Health-Check](https://eg-aa-backend.machasing.com/healthz) und die [geschützte Tagessummen-API](docs/ait-tagessummen.md) laufen im Namespace `grp-eg-aa`. Die ausgehende Prognose und der Handel wurden mit lokalen Partnerdiensten erprobt. Der gemeinsame Testmarkt steht aus.

[Meilensteine und priorisierte Aufgaben](docs/projektstand.md) · [Prüfprotokoll](docs/m3-testprotokoll.md) · [FH-Auftrag](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

## Schnellstart

In Ubuntu unter WSL2 mit Docker Desktop und Compose arbeiten. Beim ersten Einrichten Python 3.12 mit venv verwenden und die [lokale Konfiguration](docs/betrieb.md#konfiguration) bereitstellen. Eine bestehende Umgebung direkt weiterverwenden.

```bash
cd ~/projekte/eg-aa
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
```

Für jeden Start mit eingerichteter Umgebung genügen diese Befehle.

```bash
cd ~/projekte/eg-aa
bash scripts/start-lokal.sh
```

Terminal offen lassen und [localhost:8000/dashboard](http://localhost:8000/dashboard) öffnen. Für OIDC ist dieser Host exakt registriert. Port 8001 gehört zum lokalen Partnersimulator. Port 18081 dient der [internen FH-Prüfung](docs/fh-deployment.md#reguläres-fh-dashboard-intern-öffnen). Beide Datenbanken haben eigene Bestände. Bei leerem Volume die [Historie importieren](docs/betrieb.md#historie-importieren).

## Dokumentation

| Ziel | Einstieg |
|---|---|
| System und Daten verstehen | [Architektur und Fachmodell](docs/architektur.md) · [Liefertage, D+1 und Datenqualität](docs/liefertage.md) |
| Anwendung benutzen | [Dashboard und Rollen](docs/dashboard.md) · [Betrieb, Konfiguration und Tests](docs/betrieb.md) |
| Cluster betreiben | [Kubernetes, Ingress und Deployment](docs/fh-deployment.md) |
| Systeme verbinden | [Zugriffsmatrix und Partnerverträge](docs/schnittstellen.md) · [AIT-Anleitung](docs/ait-tagessummen.md) · [OpenAPI](docs/ait-tagessummen.openapi.json) |
| Schutz und Abnahme prüfen | [DFD und STRIDE](docs/sicherheit.md) · [ASVS-Matrix](docs/asvs-level-1.md) · [M3-Nachweise](docs/m3-testprotokoll.md) |

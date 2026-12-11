# EG-AA · Energiegemeinschaft

EG-AA ist die Anwendung von Team AA im Labor **Verteilte Systeme und Cloud-Technologien** der FH Salzburg, WS 2026/27. Sie liest und prüft Viertelstundenwerte aus dem OctoMesh-Mandanten `eg-aa`, erstellt Energiebilanzen und zeigt die Ergebnisse im Dashboard. Die gespeicherten Tagessummen bilden die Grundlage für längerfristige Auswertungen und den Datenabruf durch AIT.

## Inhaltsverzeichnis

- [Projektstand](#projektstand)
- [Schnellstart](#schnellstart)
- [Dokumentation](#dokumentation)

## Projektstand

EG-AA lässt sich lokal in WSL starten und läuft im FH-Kubernetes-Namespace `grp-eg-aa` mit Backend, Importer und PostgreSQL. Das FH-Portal verwendet persönliche OctoMesh-Anmeldung. Der öffentliche Health-Check bleibt separat erreichbar. Lokal sind **183 Backend-Tests** einschließlich OIDC, Rollenprüfung und PostgreSQL-Nachmeldung bestanden.

- [Aktueller Stand und nächste Schritte](docs/projektstand.md)
- [Reguläres FH-Dashboard intern öffnen](docs/fh-deployment.md#reguläres-fh-dashboard-intern-öffnen)
- [Nachweise für M3](docs/m3-testprotokoll.md)

## Schnellstart

Voraussetzungen sind WSL2 mit Ubuntu, Python 3.12, Docker mit Compose und eine lokale [Konfiguration](docs/betrieb.md#konfiguration).

```bash
cd ~/projekte/eg-aa
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
bash scripts/start-lokal.sh
```

Das Terminal offen lassen und das [Dashboard](http://127.0.0.1:8000/dashboard) öffnen. Der Start verwendet Docker Compose für PostgreSQL und den Importer sowie die lokale FastAPI-Anwendung und einen Partner-Testdienst. Einen vorhandenen Datenbestand kannst du direkt weiterverwenden. [Historie importieren](docs/betrieb.md#historie-importieren)

In einem zweiten WSL-Terminal lassen sich die Backend-Tests und der lokale AIT-/IMC-Ablauf prüfen.

```bash
cd ~/projekte/eg-aa
PYTHONPATH=backend .venv/bin/python -m pytest backend/ -q
bash scripts/test-lokal.sh
```

## Dokumentation

| Seite | Inhalt |
|---|---|
| [Dashboard-Rundgang](docs/dashboard.md) | Alle sieben Menüs, Screenshots und das lokale Prognosebeispiel |
| [Applikationsdesign der EG-AA](docs/architektur.md) | Komponenten, lokales Datenflussdiagramm (DFD), Fachmodell und Ablauf eines Liefertags |
| [Sicherheitsmodell und Prüfplan](docs/sicherheit.md) | Datenklassifikation, [DFD mit Vertrauensgrenzen](docs/sicherheit.md#datenflussdiagramm-dfd-mit-vertrauensgrenzen), [STRIDE-Bedrohungsmodell](docs/sicherheit.md#stride-bedrohungsmodell-v1) und ASVS-Prüfungen |
| [ASVS-Level-1-Matrix](docs/asvs-level-1.md) | Sicherheitsnachweise und offene Prüfungen nach OWASP ASVS 5.0.0 |
| [Betrieb und Tests](docs/betrieb.md) | WSL-Start, Konfiguration, Datenimport, Diagnose und Git-Workflow |
| [FH-Bereitstellung](docs/fh-deployment.md) | Beide FH-Dashboard-Zugänge, Manifeste und offene Betriebsaufgaben |
| [Schnittstellen und Zugriffe](docs/schnittstellen.md) | EG-AA-API, Rollen, AIT-Datenabruf und IMC-Testmarkt |
| [Projektstand und nächste Schritte](docs/projektstand.md) | Geprüfte Ergebnisse, Meilensteine, Zuständigkeiten und frühere Nachweise |
| [M3-Testprotokoll](docs/m3-testprotokoll.md) | Lokale Partner-Simulation, FH-Rollentest, AIT-Historientest und Dash0-Nachweis |

[Lehr-Repository und Aufgabenstellung](https://github.com/fhgerald/vsct-lab-studierende)

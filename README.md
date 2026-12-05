# EG-AA · Energiegemeinschaft

EG-AA ist die Anwendung von Team AA im Labor **Verteilte Systeme und Cloud-Technologien** der FH Salzburg, WS 2026/27. Sie liest und prüft Viertelstundenwerte aus dem OctoMesh-Mandanten `eg-aa`, erstellt Energiebilanzen und zeigt die Ergebnisse im Dashboard. Die gespeicherten Tagessummen bilden die Grundlage für längerfristige Auswertungen und den Datenabruf durch AIT.

## Inhaltsverzeichnis

- [Projektstand](#projektstand)
- [Schnellstart](#schnellstart)
- [Dokumentation](#dokumentation)

## Projektstand

Die **eigene FastAPI-Anwendung** läuft zur Entwicklung in WSL auf Port **8000**. Das Dashboard zeigt Tagesbilanzen, Monats- und Viertelstundenprofile, das Importprotokoll, den Verteilungsabgleich und die Grundabrechnung mit 30-Tage-Kundenverlauf. Die Prognoseansicht und die Marktabrechnung vergleichen Prognose und bestätigte IMC-Position jeweils mit dem gespeicherten Ist desselben Liefertags. PostgreSQL enthält Tagessummen für **730 vollständige Liefertage** vom 02.12.2024 bis 01.12.2026. **160 Backend-Tests** einschließlich des lokalen PostgreSQL-Nachmeldetests und der lokale AIT-/IMC-Ablauf bis zur Marktabrechnung sind geprüft. [M3-Testprotokoll](docs/m3-testprotokoll.md) · [Lokale Marktabrechnung](docs/dashboard.md#lokale-marktabrechnung)

Die Bereitstellung des eigenen Backends in `grp-eg-aa` ist lokal vorbereitet. Für Labor 4b ist der Meldeablauf lokal getestet. Offen sind die Freischaltung des Meldezugangs, der Nachweis der Verteilung D+1, das FH-Deployment und der gemeinsame Test mit AIT und IMC. [FH-Bereitstellung](docs/fh-deployment.md) · [Projektstand](docs/projektstand.md)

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
| [Betrieb und Tests](docs/betrieb.md) | WSL-Start, Konfiguration, Datenimport, Diagnose und Git-Workflow |
| [FH-Bereitstellung](docs/fh-deployment.md) | Manifeste, lokale Prüfung, Registry, Speicher und Zugänge |
| [Schnittstellen und Zugriffe](docs/schnittstellen.md) | EG-AA-API, Rollen, AIT-Datenabruf und IMC-Testmarkt |
| [Projektstand und nächste Schritte](docs/projektstand.md) | Geprüfte Ergebnisse, Meilensteine, FH-Vorbereitung und bisherige Nachweise |
| [M3-Testprotokoll](docs/m3-testprotokoll.md) | Lokale Nachweise für Abrechnung, Prognose, Testposition und Zugriffsmatrix sowie offene FH-Prüfungen |

[Lehr-Repository und Aufgabenstellung](https://github.com/fhgerald/vsct-lab-studierende)

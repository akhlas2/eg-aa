# Betrieb und Tests

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Schnittstellen](schnittstellen.md) · [Projektstand](projektstand.md)

## Inhaltsverzeichnis

- [Konfiguration](#konfiguration)
- [Lokal starten](#lokal-starten)
- [Historie importieren](#historie-importieren)
- [Tests und Fehlerdiagnose](#tests-und-fehlerdiagnose)
- [Container und Kubernetes](#container-und-kubernetes)
- [Git und Zusammenarbeit](#git-und-zusammenarbeit)

## Konfiguration

Arbeite in WSL unter `~/projekte/eg-aa`. Python 3.12 läuft in `.venv`. Docker Compose verwendet das Projekt `eg-aa`. Die lokale `.env` am Repository-Stamm ist durch `.gitignore` geschützt.

| Variablen | Zweck |
|---|---|
| `OCTO_TENANT`, `OCTO_CLIENT_ID`, `OCTO_CLIENT_SECRET` | Mandant `eg-aa` und technischer OctoMesh-Zugang |
| `OCTO_ASSETS_URL`, `OCTO_TOKEN_URL`, `ARCHIVE_ID` | OctoMesh-Hosts und Messwertarchiv für Backend und Importer |
| `API_KEY` | Eingehender technischer Schlüssel für die EG-API |
| `EG_POSTGRES_PASSWORT` | Passwort der Datenbank `eg_aa` |
| `EG_POSTGRES_HOST`, `EG_POSTGRES_PORT` | Im WSL-Backend standardmäßig `127.0.0.1:55432`, im Compose-Importer `postgres:5432` |
| `EG_AIT_TAGESSUMMEN_KEY` | Separater Bearer-Schlüssel für die EG-Historie. Der Schlüssel muss von `API_KEY` verschieden sein. |
| `TAGESSUMMEN_URL`, `TAGESSUMMEN_API_KEY` | Für Routen, die den Referenzdienst abrufen. Lokaler Standard für dessen Basis-URL ist `http://127.0.0.1:8082`. |

Die zulässigen OIDC-Einstellungen und Partnerzugänge stehen bei den [Schnittstellen](schnittstellen.md). Zugangsdaten, private kubeconfigs, personenbezogene Zählpunktzuordnungen und Datenbankkopien gehören in geschützte lokale Ablagen.

## Lokal starten

Beim ersten Start das [Python-Setup](../README.md#schnellstart) ausführen. Die lokale `.env` muss auch `EG_AIT_TAGESSUMMEN_KEY` für den Testdienst enthalten.

```bash
cd ~/projekte/eg-aa
bash scripts/start-lokal.sh
```

Das Skript startet PostgreSQL und den automatischen Importer per Compose. Die eigene FastAPI-Anwendung wird auf Port 8000, der Partner-Testdienst auf Port 8001 gestartet. Das Skript setzt `DASHBOARD_DEV_MODE=1` und `EG_PARTNER_TEST=1` für diesen lokalen Lauf und erzeugt die ausgehenden Testschlüssel beim Start. Mit **Strg+C** enden beide WSL-Prozesse. Compose und das persistente Volume `tagessummen` stehen weiter bereit.

Öffne das [Dashboard](http://127.0.0.1:8000/dashboard) oder die [API-Dokumentation](http://127.0.0.1:8000/docs). Die Dashboard-Tageswerte, die Von-bis-Qualitätsprüfung und der lokale Partnertest brauchen den Referenz-Port-Forward nicht.

## Historie importieren

Der automatische Import berücksichtigt die OctoMesh-Verteilung bis **20:30 UTC**. Er gleicht die letzten sieben Liefertage ab und holt bei einer Unterbrechung zusätzliche fehlende Tage bis zum letzten abgeschlossenen Liefertag nach.

Für eine neue Datenbank oder ein gezieltes Auffüllen sind Start- und Enddatum inklusiv. Dieser Lauf ergänzt die belegte Zweijahreshistorie und überspringt vollständig gespeicherte Tage.

```bash
cd ~/projekte/eg-aa
PYTHONPATH=backend .venv/bin/python backend/import_tagessummen.py 2024-12-02 --bis 2026-12-01 --historie
```

`--historie` arbeitet mit aggregierten OctoMesh-Werten und speichert jeden Tag einzeln. Für die erneute Auswertung eines konkreten Tags aus den Viertelstundenwerten den Importer mit diesem Datum ohne `--historie` aufrufen. Nach einem Import in der Übersicht **Aktualisieren** wählen. Längere Auswertungen zeigen den gespeicherten Stand, auch wenn OctoMesh vorübergehend nicht verfügbar ist.

## Tests und Fehlerdiagnose

```bash
cd ~/projekte/eg-aa
PYTHONPATH=backend .venv/bin/python -m pytest backend/ -q
bash scripts/test-lokal.sh
```

Der zweite Befehl setzt die laufende App aus [Lokal starten](#lokal-starten) voraus. Für das Beispiel **26.10.2026** braucht PostgreSQL den importierten **24.10.2026**. Der Test prüft den geschützten AIT-Abruf, die Prognose sowie die bestätigte IMC-Testposition über **476,265 kWh Bedarf** einschließlich Wiederholung mit gleicher Positions-ID.

| Symptom | Prüfung |
|---|---|
| Port 8000 oder 8001 belegt | Mit `ss -ltnp` den Prozess prüfen und das zuständige Startterminal verwenden. Bei einem Neustart zuerst den laufenden EG-AA-Prozess beenden. |
| Dashboard lädt mit HTTP 404 für Datenseiten | Lokalen Startbefehl und Zugriff über `127.0.0.1:8000` prüfen. Der Entwicklungsmodus ist auf Loopback beschränkt. |
| `/readyz` meldet 503 | OctoMesh-Konfiguration und ausgehenden Tokenabruf prüfen. |
| Nettoverlauf oder Importstatus fehlt | `docker compose -p eg-aa ps` aufrufen. Der Importer schreibt Status und Tagessummen nach PostgreSQL. |
| Aktueller Liefertag hat Lücken | Datenstand und Zeitpunkt der OctoMesh-Verteilung prüfen. Für einen reproduzierbaren Test den **24.10.2026** wählen. |
| `/eg/tagessummen` liefert keine Werte | `TAGESSUMMEN_URL`, Dienstschlüssel und den [Referenz-Port-Forward](#fh-referenzdienst) prüfen. |

## Container und Kubernetes

### Eigenes Image lokal

Der Build-Kontext ist der Repository-Stamm. Das Image startet als UID 10001, liefert FastAPI und das Dashboard auf Container-Port 8080.

```bash
docker build -f backend/Dockerfile -t eg-aa:local .
docker run --rm -p 127.0.0.1:18080:8080 eg-aa:local
```

`GET /healthz` auf Port 18080 prüft den Prozess. `GET /readyz` prüft zusätzlich OctoMesh-Konfiguration und Tokenabruf. Ohne Konfiguration ist dort 503 zu erwarten. Die Compose-Dienste nutzen eigene Laufzeitkonfiguration. Ein Image-Build allein startet keinen FH-Dienst.

### FH-Referenzdienst

Zugriff erfolgt aus WSL über FH-VPN mit der separaten persönlichen kubeconfig `~/.kube/cloud-lab`. Für die bestehende Referenzanwendung im FH-Namespace sind diese lesenden Prüfungen geeignet.

```bash
kubectl --kubeconfig ~/.kube/cloud-lab --context cloud-lab -n grp-eg-aa \
  get deployment,service,ingress

kubectl --kubeconfig ~/.kube/cloud-lab --context cloud-lab -n grp-eg-aa \
  port-forward svc/tagessummen 8082:80
```

Port 8082 ist die Weiterleitung des **Lehr-Referenzdiensts** für die lokalen Referenzpfade. Der lokale Übungsdienst liegt in `kind-vsct`, Namespace `grp-uebung`. Bei einem FH-VPN-Timeout zuerst Netzwerk und Kontext prüfen. Die damalige Diagnose zu WSL-Netzwerk, DNS und PodSecurity steht bei den [historischen Nachweisen](projektstand.md#historische-nachweise).

Das **eigene** EG-AA-Deployment im FH-Namespace ist ein separates Arbeitspaket. Dafür sind Image-Registry, eigene Manifeste, PostgreSQL, Secret-Provisionierung, Ingress und Betriebsprüfung vorzubereiten. [FH-Bereitstellung](projektstand.md#fh-bereitstellung)

## Git und Zusammenarbeit

Das WSL-Repository ist mit [akhlas2/eg-aa](https://github.com/akhlas2/eg-aa) verbunden. Vor einem Commit `git status --short --branch` und den Diff prüfen, die gewünschten Dateien gezielt vormerken und den Index mit `git diff --cached --check` und `git diff --cached` kontrollieren. Zum Veröffentlichen des geprüften Stands `git push origin main` verwenden. Bei fehlenden Schreibrechten das angemeldete GitHub-Konto und bei einem abweichenden Remote-Stand zuerst die Branch-Historie prüfen.

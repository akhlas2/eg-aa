# Betrieb und Tests

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Schnittstellen](schnittstellen.md) · [Projektstand](projektstand.md)

## Inhaltsverzeichnis

- [Konfiguration](#konfiguration)
- [Lokal starten](#lokal-starten)
- [Historie importieren](#historie-importieren)
- [Labor 4b · Eigene Messwerte melden](#labor-4b--eigene-messwerte-melden)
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
| `EG_DASHBOARD_DEMO_ZAEHLPUNKT` | Lokale OctoMesh-Zählpunkt-ID für die Mitgliederansicht der Rollen-Demo. Die Zuordnung wird nur im lokalen Entwicklungsmodus verwendet. |

Die zulässigen OIDC-Einstellungen und Partnerzugänge stehen bei den [Schnittstellen](schnittstellen.md). Zugangsdaten, private kubeconfigs, personenbezogene Zählpunktzuordnungen und Datenbankkopien gehören in geschützte lokale Ablagen.

## Lokal starten

Beim ersten Start das [Python-Setup](../README.md#schnellstart) ausführen. Die lokale `.env` muss auch `EG_AIT_TAGESSUMMEN_KEY` für den Testdienst enthalten.

Nach einem Laptop-Neustart zuerst **Docker Desktop** öffnen und warten, bis der Docker-Motor läuft. Dann **Ubuntu (WSL)** öffnen und die folgenden Befehle eingeben.

```bash
cd ~/projekte/eg-aa
bash scripts/start-lokal.sh
```

Das Skript startet PostgreSQL und den automatischen Importer per Compose. Die eigene FastAPI-Anwendung wird auf Port 8000, der Partner-Testdienst auf Port 8001 gestartet. Das Skript setzt `DASHBOARD_DEV_MODE=1` und `EG_PARTNER_TEST=1` für diesen lokalen Lauf und erzeugt die ausgehenden Testschlüssel beim Start. Mit **Strg+C** enden beide WSL-Prozesse. Compose und das persistente Volume `tagessummen` stehen weiter bereit.

Lass das Ubuntu-Terminal offen und öffne das [Dashboard](http://127.0.0.1:8000/dashboard) oder die [API-Dokumentation](http://127.0.0.1:8000/docs). Beim nächsten Start verwendet PostgreSQL wieder dasselbe Volume mit den bereits importierten Daten. Die lokale App liest Messwerte direkt aus OctoMesh. Für den lokalen Partnertest liest die AIT-Route die historische Zeitreihe aus PostgreSQL.

## Historie importieren

Der automatische Import berücksichtigt die OctoMesh-Verteilung bis **20:30 UTC**. Er gleicht die letzten sieben Liefertage ab und holt bei einer Unterbrechung zusätzliche fehlende Tage bis zum letzten abgeschlossenen Liefertag nach.

Für eine neue Datenbank oder ein gezieltes Auffüllen sind Start- und Enddatum inklusiv. Dieser Lauf ergänzt die belegte Zweijahreshistorie und überspringt vollständig gespeicherte Tage.

```bash
cd ~/projekte/eg-aa
PYTHONPATH=backend .venv/bin/python backend/import_tagessummen.py 2024-12-02 --bis 2026-12-01 --historie
```

`--historie` arbeitet mit aggregierten OctoMesh-Werten und speichert jeden Tag einzeln. Für die erneute Auswertung eines konkreten Tags aus den Viertelstundenwerten den Importer mit diesem Datum ohne `--historie` aufrufen. Nach einem Import in der Übersicht **Aktualisieren** wählen. Längere Auswertungen zeigen den gespeicherten Stand, auch wenn OctoMesh vorübergehend nicht verfügbar ist.

Das **Importprotokoll** im Reiter **Datenqualität** füllt sich ab dem ersten Importversuch mit dem aktualisierten Importer. Für den laufenden Compose-Importer das neue Image mit `docker compose -p eg-aa up -d --build importer` übernehmen. Fehler vor dem ersten Liefertag oder bei einem Ausfall der Datenbank stehen in der Terminalausgabe beziehungsweise den Importer-Logs.

### Viertelstunden für einen Liefertag speichern

Für den Detailimport muss der Liefertag bereits vollständig in den Tagessummen gespeichert sein. Bei Bedarf zuerst den regulären manuellen Tagesimport ausführen.

```bash
cd ~/projekte/eg-aa
.venv/bin/python backend/import_tagessummen.py 2026-10-23 --viertelstunden
```

Der Befehl speichert in PostgreSQL die kWh, das Qualitätskennzeichen und die UTC-Endzeit jeder Viertelstunde je Zählpunkt und Register. Bei einer Änderung bleibt der alte Wert als frühere Revision erhalten. Ein identischer Wiederholungsimport erzeugt keine weiteren Einträge. Der Befehl prüft die kWh-Summen, L1/L2-Mengen und Zähler je Register gegen die vorhandenen Tagessummen und gibt die daraus berechnete Netto-Tagesbilanz aus. Für Archiv-Rundungsdifferenzen gilt bei den Energiesummen eine Toleranz von 0,000000001 kWh je Register. Zuordnungen und Wertanzahlen müssen exakt übereinstimmen. Bei fehlenden Intervallen oder einem fehlgeschlagenen Abgleich wird der Vorgang zurückgerollt. Im Importprotokoll ist der Lauf als **Viertelstunden** zu sehen.

## Labor 4b · Eigene Messwerte melden

Für den lokalen Test erzeugt `plan` die Viertelstundenwerte eines Speichers. Er lädt um 12:00 Uhr Wiener Zeit mit 1 kWh und entlädt um 18:00 Uhr mit 0,8 kWh. Die anderen Intervalle enthalten explizit 0 kWh. An Zeitumstellungstagen umfasst der Plan 92 oder 100 Intervalle je Zählpunkt. Der folgende Aufruf verwendet Beispielnummern und zeigt eine Vorschau im Terminal.

```bash
cd ~/projekte/eg-aa
.venv/bin/python backend/melde_zaehler.py plan 2026-12-04 \
  --ladepunkt AT0099980000000000000000000000001 \
  --entladepunkt AT0099980000000000000000000000002
```

Nach der Freischaltung braucht der Meldeablauf die für EG-AA freigegebenen Zählpunktnummern und einen eigenen Client mit der Rolle `MeterReporter`. Die Konfiguration liegt in Umgebungsvariablen oder in `~/.config/eg-aa/meter-reporter.env` außerhalb des Git-Repositories mit Dateirechten `600`. [Kursauftrag und Meldevertrag](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/05-eigene-zaehler.md) · [Zugangsdaten im Labor](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/02-zugang.md)

| Variable | Wert |
|---|---|
| `EG_METER_ADAPTER_URL` | Bestätigte Adapterbasis für EG-AA, laut Kurs `https://adapter-eg-aa.machasing.com/eg-aa` |
| `EG_METER_TOKEN_URL` | Von der Betreuung bestätigte Token-Adresse |
| `EG_METER_CLIENT_ID` | Client-ID für `MeterReporter` |
| `EG_METER_CLIENT_SECRET` | Client-Secret aus der sicheren Übergabe |

Den Zugang nach der Freischaltung zuerst lesend prüfen. Dieser Aufruf verwendet die vorläufige Adapterbilanz für einen Slot und erwartet den fachlichen Status `ok`.

```bash
.venv/bin/python backend/melde_zaehler.py zugang
```

1. Mit den freigegebenen Nummern und dem vorgesehenen Liefertag `anmelden` anstelle von `plan` verwenden. Der Aufruf meldet beide Zählpunkte mit der jeweiligen Richtung und dem vorgesehenen Teilnahmestart an.
2. Für denselben Liefertag `melden` verwenden. Für den vollständigen Tagesplan liegt das Zeitfenster nach Ende des Liefertags und vor dem Meldeschluss um **06:00 Uhr Wiener Zeit am Folgetag**. Der Melde-Adapter bestätigt den fachlichen Status in der Antwort.
3. Optional lässt sich mit `bilanz` und beiden Nummern die vorläufige Adapterbilanz der letzten vier Intervalle abrufen. Dafür entfällt der Liefertag im Aufruf. Den endgültigen Nachweis nach der abendlichen Verteilung **D+1** im Portal unter **Energiemengen** erbringen. Die gemeldeten Zählpunkte, den Liefertag und die verteilten Mengen festhalten und mit Tagesbilanz und Deckungsgrad im EG-AA-Dashboard abgleichen.

Die lokale Zugriffsmatrix lässt sich mit `.venv/bin/python -m pytest -q backend/test_melde_zaehler.py` reproduzieren. Der simulierte Adapter bestätigt den eigenen `MeterReporter`, weist die fehlende Berechtigung und den falschen Mandanten mit HTTP 403 ab und prüft auch den Fall HTTP 401. Die Zuordnung und Freischaltung im FH-Labor werden anschließend mit `zugang` am echten Adapter geprüft.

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
| `/eg/tagessummen` liefert keine Werte | Bei 401 den eingehenden `API_KEY` prüfen. Bei 502 den OctoMesh-Zugang über `/readyz` und die Archivkonfiguration prüfen. |

## Container und Kubernetes

### Eigenes Image lokal

Der Build-Kontext ist der Repository-Stamm. Das Image startet als UID 10001, liefert FastAPI und das Dashboard auf Container-Port 8080.

```bash
docker build -f backend/Dockerfile -t eg-aa:local .
docker run --rm -p 127.0.0.1:18080:8080 eg-aa:local
```

`GET /healthz` auf Port 18080 prüft den Prozess. `GET /readyz` prüft zusätzlich OctoMesh-Konfiguration und Tokenabruf. Ohne Konfiguration ist dort 503 zu erwarten. Die Compose-Dienste nutzen eigene Laufzeitkonfiguration. Ein Image-Build allein startet keinen FH-Dienst.

### FH-Namespace prüfen

Zugriff erfolgt aus WSL über FH-VPN mit der separaten persönlichen kubeconfig `~/.kube/cloud-lab`. So siehst du die vorhandenen Anwendungen und ihren Speicher.

```bash
kubectl --kubeconfig ~/.kube/cloud-lab --context cloud-lab -n grp-eg-aa \
  get deployment,statefulset,service,ingress,pvc
```

Der frühere FH-Lehrdienst `tagessummen` ist entfernt. Der lokale Übungsdienst liegt in `kind-vsct`, Namespace `grp-uebung`. Bei einem FH-VPN-Timeout zuerst Netzwerk und Kontext prüfen. Die damalige Diagnose zu WSL-Netzwerk, DNS und PodSecurity steht bei den [historischen Nachweisen](projektstand.md#historische-nachweise).

Der [FH-Bereitstellungsplan](fh-deployment.md) beschreibt die vorbereiteten Manifeste, die lokale Prüfung und die offenen Punkte für den ersten Betrieb im Zielnamespace.

## Git und Zusammenarbeit

Das WSL-Repository ist mit [akhlas2/eg-aa](https://github.com/akhlas2/eg-aa) verbunden. Vor einem Commit `git status --short --branch` und den Diff prüfen, die gewünschten Dateien gezielt vormerken und den Index mit `git diff --cached --check` und `git diff --cached` kontrollieren. Zum Veröffentlichen des geprüften Stands `git push origin main` verwenden. Bei fehlenden Schreibrechten das angemeldete GitHub-Konto und bei einem abweichenden Remote-Stand zuerst die Branch-Historie prüfen.

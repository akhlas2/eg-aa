# Betrieb und Tests

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Schnittstellen](schnittstellen.md) · [Projektstand](projektstand.md)

## Inhaltsverzeichnis

- [Konfiguration](#konfiguration)
- [Lokal starten](#lokal-starten)
- [Historie importieren](#historie-importieren)
- [Labor 4b · Eigene Messwerte melden](#labor-4b--eigene-messwerte-melden)
- [Tests und Fehlerdiagnose](#tests-und-fehlerdiagnose)
- [M4-Randfälle lokal prüfen](#m4-randfälle-lokal-prüfen)
- [PostgreSQL-Wiederherstellung prüfen](#postgresql-wiederherstellung-prüfen)
- [PostgreSQL-Ausfall prüfen](#postgresql-ausfall-prüfen)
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
| `EG_AIT_TAGESSUMMEN_KEY` | Nur für den Simulator mit `EG_PARTNER_TEST=1` und Loopback auf Client und Host. Der Schlüssel muss von `API_KEY` verschieden sein. |
| `EG_DASHBOARD_DEMO_ZAEHLPUNKT` | Lokale OctoMesh-Zählpunkt-ID für die Mitgliederansicht der Rollen-Demo. Die Zuordnung wird nur im lokalen Entwicklungsmodus verwendet. |
| `OIDC_CLIENT_ID`, `OIDC_ISSUER`, `OIDC_TENANT`, `OIDC_SCOPE` | `eg-aa-portal`, `https://connect.machasing.com/`, `eg-aa`, `openid profile email role` |
| `OIDC_SECRET` | Secret des persönlichen Portal-Clients, lokal nur in `.env` und in FH nur im Kubernetes-Secret |
| `OIDC_REDIRECT_URI`, `OIDC_POST_LOGOUT_REDIRECT_URI` | Lokal `http://localhost:8000/callback/` und `http://localhost:8000/`. Beide Adressen müssen exakt zur Client-Registrierung passen. |

Der lokale Start erzeugt zwei temporäre ausgehende Testschlüssel und setzt die Partnerziele auf `127.0.0.1:8001`. Die Variablen `EG_AIT_CLIENT_ID`, `EG_AIT_CLIENT_SECRET`, `EG_AIT_TOKEN_URL` und `EG_AIT_TENANT` dienen dem separaten Test als AIT-Aufrufer. Der Ressourcenserver benötigt diese Zugangsdaten nicht. Für ein reales Mitglied braucht das Backend `EG_OIDC_MITGLIEDER_DATEI` mit dem Pfad zu einer geschützten JSON-Zuordnung von `sub` zu einer Liste von Zählpunkt-IDs.

Die zulässigen OIDC-Einstellungen und Partnerzugänge stehen bei den [Schnittstellen](schnittstellen.md). Zugangsdaten, private kubeconfigs, personenbezogene Zählpunktzuordnungen und Datenbankkopien gehören in geschützte lokale Ablagen.

## Lokal starten

Beim ersten Start das [Python-Setup](../README.md#schnellstart) ausführen. Die lokale `.env` muss auch `EG_AIT_TAGESSUMMEN_KEY` für den Testdienst enthalten.

Nach einem Laptop-Neustart zuerst **Docker Desktop** öffnen und warten, bis der Docker-Motor läuft. Dann **Ubuntu (WSL)** öffnen und die folgenden Befehle eingeben.

```bash
cd ~/projekte/eg-aa
bash scripts/start-lokal.sh
```

Das Skript startet PostgreSQL und den automatischen Importer per Compose. FastAPI läuft auf Port 8000 und der Partner-Testdienst auf Port 8001. Bei vorhandener OIDC-Konfiguration deaktiviert das Skript den lokalen Demo-Modus. Der lokale Partner-Testdienst bleibt verfügbar. Mit **Strg+C** enden beide WSL-Prozesse. Compose und das persistente Volume `tagessummen` stehen weiter bereit.

Lass das Ubuntu-Terminal offen und öffne das [Dashboard](http://localhost:8000/dashboard). Klicke **Mit OctoMesh anmelden** und gib deine FH-Zugangsdaten ausschließlich bei OctoMesh ein. Für den Browser-Login `localhost` verwenden, weil der OAuth-Rücksprung auf genau diesen Namen registriert wurde. Beim nächsten Start verwendet PostgreSQL wieder dasselbe Volume. Für den lokalen Partnertest liest die AIT-Route die historische Zeitreihe aus PostgreSQL. `scripts/test-lokal.sh` setzt für seine anonymen Browser-API-Aufrufe einen separaten lokalen Lauf im Entwicklungsmodus ohne OIDC-Konfiguration voraus. Die automatisierten Sicherheits- und Fachtests lassen sich auch mit eingerichteter Portal-Konfiguration ausführen.

### Lokale Kundenanmeldung

Beim normalen Start mit `bash scripts/start-lokal.sh` ist die Kundenanmeldung auf [localhost:8000/dashboard](http://localhost:8000/dashboard) automatisch verfügbar. Die vorhandenen Konten werden beim Anmelden aus PostgreSQL gelesen. Der Start legt keine Konten an und setzt keine Passwörter zurück. Bei Bedarf deaktiviert `EG_KUNDENLOGIN=0 bash scripts/start-lokal.sh` das Formular für diesen Start. Die Beschränkung auf Loopback, lokale OIDC-Konfiguration und lokales PostgreSQL bleibt bestehen. Der FH-Cluster ist davon unabhängig.

Für den Vergleich zwei getrennte Browsersitzungen verwenden, etwa ein normales und ein privates Fenster. In jeder Sitzung mit einer anderen Kundennummer anmelden und den 10.12.2026 aufrufen. Die Tagesansicht prüft die Kundenzuordnung anhand der Sitzung und der aktuellen OctoMesh-Stammdaten. Sie zeigt die eigenen aktiven Zählpunkte, Verbrauch, Erzeugung und EG-Anteile mit Euro-Vorschau. Der Zugriff auf die Gesamtabrechnung muss in beiden Sitzungen mit HTTP 403 scheitern. Die Abmeldung in einem Fenster darf die andere Sitzung nicht beenden.

### Persönliches Kundenpasswort

Mit dem gültigen Passwort öffnet sich die Tagesansicht direkt. Das gilt auch beim ersten Login und nach einem Zurücksetzen durch den Admin.

Neue Start- und Resetpasswörter gelten ab Ausgabe fünf Kalendermonate. Nach Ablauf zeigt die Kundenverwaltung **Startpasswort abgelaufen**. Dann ist ein Reset nötig. Freigeben verlängert die Frist nicht. Bereits laufende Sitzungen behalten ihre eigene Laufzeit. Beim ersten Kontenzugriff ergänzt das Backend die Spalte `start_gueltig_bis`. Bestehende Konten haben weder ein bekanntes Ausgabedatum noch einen gespeicherten Passworttyp und bleiben bis zum nächsten Reset unbefristet.

**Passwort ändern** ist freiwillig. Ein selbst gewähltes Passwort hat kein Ablaufdatum. Häufig verwendete Passwörter werden abgelehnt. Dafür das aktuelle Passwort eingeben und das neue Passwort mit 15 bis 128 Zeichen zweimal eintragen. Abbrechen behält das bisherige Passwort. Beim Speichern enden alle bisherigen Sitzungen dieses Kontos. Die Passwörter anderer Kunden und die OctoMesh-Anmeldung bleiben unverändert.

Unter **Passwort vergessen?** steht der Weg zur EG-AA-Administration. Nach Identitätsprüfung kann der Admin ein neues Startpasswort erzeugen und sicher übergeben. EG-AA versendet keine E-Mails. Eine eventuell vorhandene lokale Startpasswortdatei wird beim Passwortwechsel nicht aktualisiert. Sie enthält danach nur den ungültigen früheren Wert.

### Kundenverwaltung im Dashboard

Über **Mit OctoMesh anmelden** mit dem persönlichen EG-AA-Administratorkonto anmelden. Unter **Kundenverwaltung** nach Name oder Kundennummer suchen und bei Bedarf den Kontostatus filtern. Die Anwendung liest die Kunden aus OctoMesh. Die Tabelle `lokale_kundenkonten` liegt in der jeweiligen PostgreSQL-Datenbank. [FH-Konten](fh-deployment.md#kundenkonto-in-fh-testen) und lokale Konten sind getrennt.

| Aktion | Ergebnis |
|---|---|
| Konto anlegen | Die Kundennummer dient als Anmeldename. Das Konto ist mit der eindeutigen OctoMesh-Kunden-ID verknüpft. |
| Sperren | Die laufenden Kundensitzungen enden und weitere Anmeldungen werden abgelehnt. |
| Freigeben | Ein noch gültiges Passwort kann wieder verwendet werden. Beendete Sitzungen bleiben ungültig. |
| Passwort zurücksetzen | Das neue Passwort gilt sofort und kann freiwillig geändert werden. Aktive Sitzungen enden. Der Sperrstatus bleibt erhalten. |

Beim Anlegen und Zurücksetzen das neue Zufallspasswort im Bestätigungsfenster einmalig übernehmen und sicher übergeben. Nach dem Schließen ist es nicht mehr abrufbar. Die Datenbank enthält einen gesalzenen scrypt-Hash. Das Dashboard schreibt keine Passwortdatei. Bei einer verlorenen Übergabe das Passwort erneut zurücksetzen.

Für zuvor per `scripts/kundentest.py` eingerichtete Konten gilt die Datei `~/.config/eg-aa/kunde-KUNDENNUMMER.passwort` nur bis zum ersten Wechsel oder Zurücksetzen. Die Datei nach Übernahme ins persönliche Passwortmanagement entfernen. Der lokale Test ersetzt keinen Nachweis der FH-Mitgliederrolle.

Der optionale Test `EG_KONTEN_DB_TEST=1 PYTHONPATH=backend .venv/bin/python -m pytest -q backend/test_kundenverwaltung.py` verwendet eine temporäre PostgreSQL-Tabelle und eine simulierte, signierte OIDC-Anmeldung.

## Historie importieren

Die **Stammdaten** gehören zum OctoMesh-Mandanten. Das FH-Skript verarbeitet Kunden, Anlagen, Verbraucher und Erzeuger in dieser Reihenfolge. Vor Änderungen einen Probelauf ausführen und die bestehenden `rtId`-Zuordnungen bewahren. Für zusätzliche simulierte Punkte müssen Quelle `Simulated`, Status `Active` und Teilnahmezeitraum passen. Beim Speicher mit selbst gemeldeten Werten gilt stattdessen der [Labor-4b-Ablauf](#labor-4b--eigene-messwerte-melden). [FH-Stammdaten](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/06-stammdaten-import.md) · [Simulation](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/04-daten-und-simulation.md)

**Messwerte** gelangen über einen eigenen Import in die jeweilige PostgreSQL-Datenbank. Ein frisch eingerichtetes Volume startet mit einem kurzen Nachimportfenster. Für historische Referenztage ist der Zeitraum gezielt einzulesen.

Für eine neue Datenbank oder ein gezieltes Auffüllen sind Start- und Enddatum inklusiv. Dieser Lauf ergänzt die belegte Zweijahreshistorie und überspringt Tage, deren gespeicherte Register und Intervalle vollständig zur erwarteten Teilnahme passen.

```bash
cd ~/projekte/eg-aa
PYTHONPATH=backend .venv/bin/python backend/import_tagessummen.py 2024-12-02 --bis 2026-12-01 --historie
```

`--historie` arbeitet mit aggregierten OctoMesh-Werten und speichert jeden Tag einzeln. Für die Historie und den automatischen Import zählt die Teilnahme am jeweiligen Liefertag. Fehlende erwartete Mengen bleiben leer. Für die erneute Auswertung eines konkreten Tags aus den Viertelstundenwerten den Importer mit diesem Datum ohne `--historie` aufrufen. Nach einem Import in der Übersicht **Aktualisieren** wählen. Längere Auswertungen zeigen den gespeicherten Stand, auch wenn OctoMesh vorübergehend nicht verfügbar ist.

Das **Importprotokoll** im Reiter **Datenqualität** füllt sich ab dem ersten Importversuch mit dem aktualisierten Importer. Für den laufenden Compose-Importer das neue Image mit `docker compose -p eg-aa up -d --build importer` übernehmen. Fehler vor dem ersten Liefertag oder bei einem Ausfall der Datenbank stehen in der Terminalausgabe beziehungsweise den Importer-Logs.

### FH-Import prüfen

[Zeitplan, Dashboard-Status und Berechnungsregeln](liefertage.md)

Der automatische Importer fragt in beiden Umgebungen alle fünf Minuten ab, ob der nächste Tageslauf fällig ist. Die Schwelle liegt bei 20:30 UTC, im Wiener Winter also bei 21:30 Uhr. Jeder Tageslauf liest die letzten sieben abgeschlossenen Liefertage erneut, einschließlich bereits gespeicherter, aber unvollständiger Tage. Bei Unterbrechungen erweitert er den Zeitraum ab dem Folgetag des letzten gespeicherten Tags. Vor 20:30 UTC endet das Fenster bei vorgestern, danach bei gestern. Bei einem technischen Fehler versucht der Dienst es nach fünf Minuten erneut. Ein erfolgreich gespeicherter Lauf kann weiterhin fehlende Intervalle enthalten. Die Oberfläche zeigt dann sowohl den Zeitpunkt des letzten erfolgreichen Imports als auch die Datenlücke.

Mit verbundenem FH-VPN die Funktion `fh` aus dem [FH-Runbook](fh-deployment.md#nachweis-und-selbsttest) in WSL definieren und die letzten Läufe lesen.

```bash
fh get deployment eg-aa-importer
fh logs deployment/eg-aa-importer --since=72h
```

Den FH-Import als Admin im Portal unter **Datenqualität** oder über autorisierte lesende PostgreSQL-Abfragen prüfen. Das lokale Dashboard hat einen eigenen Datenbestand. Sein **Importprotokoll** und die **Tageswerte als Tabelle** zeigen den lokalen Importstand. [FH-Betriebsprüfung](fh-deployment.md#nachweis-und-selbsttest)

Falls OctoMesh Werte für einen Liefertag außerhalb des Sieben-Tage-Fensters nachliefert, können wir diesen Tag gezielt im FH-Importer erneut einlesen. Beispiel für den 06.12.2026 nach bestätigter Nachlieferung.

```bash
fh exec deployment/eg-aa-importer -- python backend/import_tagessummen.py 2026-12-06
```

### Viertelstunden für einen Liefertag speichern

Für den Detailimport muss der Liefertag bereits vollständig in den Tagessummen gespeichert sein. Bei Bedarf zuerst den regulären manuellen Tagesimport ausführen.

```bash
cd ~/projekte/eg-aa
.venv/bin/python backend/import_tagessummen.py 2026-10-23 --viertelstunden
```

Der Befehl speichert in PostgreSQL die kWh, das Qualitätskennzeichen und die UTC-Endzeit jeder Viertelstunde je Zählpunkt und Register. Bei einer Änderung bleibt der alte Wert als frühere Revision erhalten. Ein identischer Wiederholungsimport erzeugt keine weiteren Einträge. Der Befehl prüft die kWh-Summen, L1/L2-Mengen und Zähler je Register gegen die vorhandenen Tagessummen und gibt die daraus berechnete Netto-Tagesbilanz aus. Für Archiv-Rundungsdifferenzen gilt bei den Energiesummen eine Toleranz von 0,000000001 kWh je Register. Zuordnungen und Wertanzahlen müssen exakt übereinstimmen. Bei fehlenden Intervallen oder einem fehlgeschlagenen Abgleich wird der Vorgang zurückgerollt. Im Importprotokoll ist der Lauf als **Viertelstunden** zu sehen.

## Labor 4b · Eigene Messwerte melden

### Prüfstand vom 12.12.2026 · Sonnenwerk

**In OctoMesh angelegt und zurückgelesen.** Im Mandanten `eg-aa` gehört die Anlage „EG-AA Labor 4b Speicher Sonnenwerk“ zum Beispielkunden **1004 · EG-AA Labor 4b Sonnenwerk**. Beide Zählpunkte haben die Datenquelle `SELF_REPORTED`, den Status `NEW` und einen Aufteilungsfaktor von 100 %. Es gibt noch keinen Teilnahmezeitraum. Vor einer Registrierung die vorhandene Zuordnung prüfen, damit keine doppelten Stammdaten entstehen.

| Zählpunkt | Nummer | Richtung |
|---|---|---|
| EG-AA 4b Sonnenwerk Laden | `AT0099980000000000000000000004401` | `consumption` |
| EG-AA 4b Sonnenwerk Entladen | `AT0099980000000000000000000004402` | `production` |

**Nur lokal getestet.** Im Projektordner unter `outputs/EG-AA-Labor4b-20261212/` liegen außerhalb des Repositories die vier Stammdaten-CSVs mit `rtId`, die Datei `Sonnenwerk.xlsx`, `Messwerte.csv` und fünf JSON-Tagesmeldungen. Die Profile vom 13. bis 17.12.2026 enthalten 5 × 96 Viertelstunden je Richtung, insgesamt 960 Werte. Excel, CSV und JSON stimmen überein. Beide Registrierungen und die Tagesmeldungen wurden mit einem simulierten Adapter geprüft. Alle neun Tests in `backend/test_melde_zaehler.py` bestanden.

**Warum die Live-Prüfung offen ist.** Der lesende Aufruf `POST https://adapter-eg-aa.machasing.com/eg-aa/communityBalance` scheiterte unter Windows und WSL an der DNS-Auflösung des Hostnamens. Der Adapter lieferte daher keinen HTTP-Status. Der Tokenabruf mit `eg-aa-api`, `scope=octo_api` und `acr_values=tenant:eg-aa` gelang. Im Token fehlte die laut FH erforderliche Rolle `MeterReporter`. Die Registrierung über `/registerMeteringPoint` und die Meldung über `/meterReadings` stehen aus. Es wurden keine Messwerte übertragen.

**Vor dem Fortsetzen** mit der Betreuung Adapteradresse, Freischaltung, Meldeclient und Übernahme der bestehenden Zählpunkte samt Kunde und Anlage klären. Der manuelle Teilnahmezeitraum auf [FH-Seite 04](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/04-daten-und-simulation.md) gehört zur Anleitung für simulierte Zähler. Bei der Adapterregistrierung für `SelfReported` den Beginn über `participationFrom` abstimmen und anschließend je Zählpunkt den Zeitraum und die Messanker prüfen.

### Lokale Vorschau und spätere Meldung

Für den lokalen Test erzeugt `plan` die Viertelstundenwerte eines Speichers. Er lädt um 12:00 Uhr Wiener Zeit mit 1 kWh und entlädt um 18:00 Uhr mit 0,8 kWh. Die anderen Intervalle enthalten explizit 0 kWh. An Zeitumstellungstagen umfasst der Plan 92 oder 100 Intervalle je Zählpunkt. Die Beispielnummern unten sind ausschließlich für die lokale Vorschau mit `plan` bestimmt. Für die spätere Meldung die bestätigten Sonnenwerk-Nummern aus der Tabelle verwenden.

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

1. Nach der Freigabe den Registrierungsstand prüfen. Bei Bedarf beide bestätigten Nummern mit Richtung, passendem Anzeigenamen, Teilnahmestart und Faktor über `/registerMeteringPoint` anmelden. Bei gleicher Nummer und Richtung ist die Registrierung laut Kursvertrag wiederholbar.
2. Nur abgeschlossene Viertelstunden ab Teilnahmebeginn senden. Für einen vollständigen Tagesplan liegt das Zeitfenster nach Ende des Liefertags und vor **06:00 Uhr Wiener Zeit am Folgetag**. Für bereits gesperrte Tage (`DAY_FROZEN`) neue Profile für offene Tage erstellen. Der Befehl `melden` erzeugt den Standardplan und liest die JSON-Dateien nicht ein. Für die Sonnenwerk-Profile jeweils den geprüften Tagesinhalt an `/meterReadings` senden. Auch bei HTTP 200 den fachlichen `status` und mögliche Teilfehler prüfen.
3. Optional lässt sich mit `bilanz` und beiden Nummern die vorläufige Adapterbilanz der letzten vier Intervalle abrufen. Dafür entfällt der Liefertag im Aufruf. Den endgültigen Nachweis nach der abendlichen Verteilung **D+1** im Portal unter **Energiemengen** erbringen. Die gemeldeten Zählpunkte, den Liefertag und die verteilten Mengen festhalten und mit Tagesbilanz und Deckungsgrad im EG-AA-Dashboard abgleichen.

Die lokale Zugriffsmatrix lässt sich mit `.venv/bin/python -m pytest -q backend/test_melde_zaehler.py` reproduzieren. Der simulierte Adapter bestätigt den eigenen `MeterReporter`, weist die fehlende Berechtigung und den falschen Mandanten mit HTTP 403 ab und prüft auch den Fall HTTP 401. Die Zuordnung und Freischaltung im FH-Labor werden anschließend mit `zugang` am echten Adapter geprüft.

## Tests und Fehlerdiagnose

```bash
cd ~/projekte/eg-aa
docker compose -p eg-aa ps -a
PYTHONPATH=backend .venv/bin/python -m pytest backend/ -q
```

Die Standardsuite überspringt den Nachmeldetest. Für den vollständigen Lauf mit erreichbarem lokalem PostgreSQL `EG_M4_POSTGRES_TEST=1 PYTHONPATH=backend .venv/bin/python -m pytest backend/ -q` ausführen. Bei gestoppter Datenbank zuerst den [lokalen Start](#lokal-starten) ausführen. Bei einem Abbruch des Importers die letzten Importversuche und Fehler prüfen.

**Mit persönlicher Anmeldung** als Admin den [Partnerlauf im Browser](m3-testprotokoll.md#lokal-wiederholen) durchführen. **Nur im separaten Entwicklungsbetrieb ohne OIDC** kann `bash scripts/test-lokal.sh` die anonymen lokalen Admin-Aufrufe ausführen. Der Test setzt einen laufenden Simulator und den vollständigen 24.10.2026 in PostgreSQL voraus. Er prüft für den 26.10.2026 eine Position über 476,265 kWh Bedarf und dieselbe Positions-ID bei Wiederholung. Die bestehende OIDC-Konfiguration für den Test beibehalten und den zum Betriebsmodus passenden Weg wählen.

| Symptom | Prüfung |
|---|---|
| Port 8000 oder 8001 belegt | Mit `ss -ltnp` den Prozess prüfen und das zuständige Startterminal verwenden. Bei einem Neustart zuerst den laufenden EG-AA-Prozess beenden. |
| Dashboard lädt mit HTTP 404 für Datenseiten | Am registrierten Host `localhost:8000` anmelden und Sitzung prüfen. Der Entwicklungsmodus ist auf Loopback beschränkt. |
| `/readyz` meldet 503 | OctoMesh-Konfiguration und ausgehenden Tokenabruf prüfen. |
| Nettoverlauf oder Importstatus fehlt | `docker compose -p eg-aa ps` aufrufen. Der Importer schreibt Status und Tagessummen nach PostgreSQL. |
| Aktueller Liefertag hat Lücken | Datenstand und Zeitpunkt der OctoMesh-Verteilung prüfen. Für einen reproduzierbaren Test den **24.10.2026** wählen. |
| `/eg/tagessummen` liefert keine Werte | Bei 401 den eingehenden `API_KEY` prüfen. Bei 502 den OctoMesh-Zugang über `/readyz` und die Archivkonfiguration prüfen. |

## M4-Randfälle lokal prüfen

Docker Desktop öffnen. Falls das lokale EG-AA-PostgreSQL noch steht, in WSL starten. Der gezielte Prüflauf verwendet simulierte Messwerte. Für den Nachmeldetest legt PostgreSQL ein isoliertes Schema innerhalb einer Transaktion an, die am Testende zurückgerollt wird.

```bash
cd ~/projekte/eg-aa
docker compose -p eg-aa up -d --wait postgres
EG_M4_POSTGRES_TEST=1 .venv/bin/python -m pytest -v backend/test_m4_randfaelle.py
```

| Testfall | Erwartetes Ergebnis |
|---|---|
| Tag ohne Erzeugung | Bei 96 kWh Verbrauch und 0 kWh Erzeugung entstehen 96 kWh Bedarf. Der Deckungsgrad ist 0 %. Die Überschussquote bleibt offen, weil die eingebrachte Erzeugung null ist. Ein fehlendes Register führt stattdessen zum Status „unvollständig“. |
| Nachgemeldeter Messwert | Die Bilanz ist zunächst unvollständig. Nach der Meldung ergibt sie −72,000 kWh. Nach einer Korrektur zeigt die Bilanz −72,500 kWh und das Detailprofil zeigt die neueste Revision. Eine identische Wiederholung erzeugt keine weitere Zeile. |
| L3 in der Abrechnung | L1 und L2 werden berücksichtigt. Zwei L3-Intervalle bleiben aus Energiemengen und Euro-Vorschau ausgeschlossen und werden separat gezählt. |

Der Lauf endet mit **3 passed**. Für die gesamte Suite mit dem PostgreSQL-Test denselben Aufruf mit `backend` statt der einzelnen Testdatei ausführen. Die Standardsuite überspringt den Nachmeldetest ohne `EG_M4_POSTGRES_TEST=1`. [Aufgaben des EG-Teams für M4](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#aufgaben-nach-meilenstein)

## PostgreSQL-Wiederherstellung prüfen

Docker Desktop öffnen und in Ubuntu (WSL) ausführen.

```bash
cd ~/projekte/eg-aa
docker compose -p eg-aa up -d --wait postgres
PYTHONPATH=backend .venv/bin/python scripts/test-postgres-restore.py
```

Der Prüflauf erstellt mit `pg_dump` eine Sicherung des lokalen PostgreSQL auf `127.0.0.1:55432`. Der Datenvergleich verwendet denselben Datenbank-Snapshot wie die Sicherung. `pg_restore` spielt das Archiv in einen frischen PostgreSQL-Container ohne Netzwerkanschluss ein. Danach vergleicht der Prüflauf Zeilenanzahl und SHA-256-Prüfsumme der nach Primärschlüssel sortierten Daten. Testcontainer und temporäres Archiv werden am Ende entfernt.

| Nachweis am 04.12.2026 | Ergebnis |
|---|---:|
| Archivgröße | 339.946 Byte |
| Tagessummen | 26.316 Zeilen mit identischer Prüfsumme |
| Viertelstunden | 20.736 Zeilen mit identischer Prüfsumme |
| Importstatus | 1 Zeile mit identischer Prüfsumme |
| Importprotokoll | 10 Zeilen mit identischer Prüfsumme |

Die Zeilenzahlen wachsen mit weiteren Importen. Der reproduzierbare Nachweis ist „SHA-256 stimmt überein“ für jede der geprüften Tabellen. Für den FH-Nachweis den Ablauf in einer freigegebenen Testumgebung mit einer Sicherung und den vereinbarten Betriebsverfahren wiederholen. [Kursmeilenstein M4](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md#meilensteine)

## PostgreSQL-Ausfall prüfen

Docker Desktop öffnen und in Ubuntu (WSL) ausführen. Der Lauf verwendet das lokale Image `postgres:16`. Er startet ein eigenes FastAPI-Testbackend und einen PostgreSQL-Testcontainer mit synthetischen Messwerten für den 23.10.2026. Testbackend, Container und Testvolume werden am Ende entfernt.

```bash
cd ~/projekte/eg-aa
PYTHONPATH=backend .venv/bin/python scripts/test-postgres-ausfall.py
```

| Phase | Prozessstatus und Dashboard-Seite | Importstatus, Nettoverlauf, Monatsprofil und Tagesprofil |
|---|---|---|
| Vor dem Ausfall | HTTP 200 | HTTP 200 mit Testmesswerten |
| Während des Ausfalls | HTTP 200 | HTTP 503 mit verständlicher Fehlermeldung |
| Nach dem Neustart | HTTP 200 | HTTP 200 mit denselben Daten wie vor dem Ausfall |

Für den sichtbaren Nachweis `--ansehen` an den Befehl anhängen. Die ausgegebene Testadresse in einem privaten Browserfenster öffnen und unter **Übersicht** auf den Datenbankstatus achten. Nach dem ersten Enter **Übersicht aktualisieren** anklicken. Die Anzeige meldet „Datenbankstatus gerade nicht verfügbar“. Nach dem zweiten Enter erneut aktualisieren. Der importierte Liefertag und der Nettoverlauf erscheinen wieder. Das dritte Enter beendet den Prüflauf. Die Anzeige zum direkt aus OctoMesh geladenen Liefertag bleibt im getrennten Test ohne Live-Daten.

Der Lauf weist den lokalen PostgreSQL-Ausfall nach. Für FH fehlt ein abgestimmter Ausfallnachweis. [Kursmeilenstein M4](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md#meilensteine)

## Container und Kubernetes

### Eigenes Image lokal

Der Build-Kontext ist der Repository-Stamm. Das Image startet als UID 10001, liefert FastAPI und das Dashboard auf Container-Port 8080.

```bash
docker build -f backend/Dockerfile -t eg-aa:local .
docker run --rm -p 127.0.0.1:18080:8080 eg-aa:local
```

`GET /healthz` auf Port 18080 prüft den Prozess. `GET /readyz` prüft zusätzlich OctoMesh-Konfiguration und Tokenabruf. Ohne Konfiguration ist dort 503 zu erwarten. Die Compose-Dienste nutzen eigene Laufzeitkonfiguration. Ein Image-Build allein startet keinen FH-Dienst.

### FH-Namespace prüfen

[Clusterzugang, Port-Forward und Rollout](fh-deployment.md) · [Historische kind-Übungen](projektstand.md#historische-nachweise)

## Git und Zusammenarbeit

Das WSL-Repository ist mit [akhlas2/eg-aa](https://github.com/akhlas2/eg-aa) verbunden. Vor einem Commit `git status --short --branch` und den Diff prüfen, die gewünschten Dateien gezielt vormerken und den Index mit `git diff --cached --check` und `git diff --cached` kontrollieren. Zum Veröffentlichen des geprüften Stands `git push origin main` verwenden. Bei fehlenden Schreibrechten das angemeldete GitHub-Konto und bei einem abweichenden Remote-Stand zuerst die Branch-Historie prüfen.


### Handelsjournal in PostgreSQL

Bei einer neuen lokalen Datenbank nach dem Start von PostgreSQL einmal im Projektordner ausführen.

```bash
docker compose -p eg-aa exec -T postgres psql -U eg_aa -d eg_aa -v ON_ERROR_STOP=1 -1 < scripts/handelsjournal.sql
```

Die Tabellen handelsauftraege, handelszuteilungen und handelsbuchungen liegen in eg_aa.
Die Auftrags-ID entspricht beim POST dem Idempotency-Key. Das Journal enthält den
ursprünglichen Anfragetext und die bestätigte Position. Bei unklarer Antwort zuerst
den Plattformstand prüfen und nur in derselben Umgebung wiederholen.

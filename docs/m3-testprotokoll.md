# M3-Testprotokoll · EG-AA

[Projektstand](projektstand.md) · [Lokaler Betrieb](betrieb.md#lokal-starten) · [Schnittstellen](schnittstellen.md) · [FH-Bereitstellung](fh-deployment.md)

## Prüfung am 27.12.2026

### Rollen und Sitzungen

Anwendungsstand `1b4d8b0` mit fünf zusätzlichen Testfällen. In Ubuntu/WSL aus dem Repository ausgeführt.

```bash
EG_M4_POSTGRES_TEST=1 EG_KONTEN_DB_TEST=1 .venv/bin/python -B -m pytest -q -p no:cacheprovider backend/
```

**244 bestanden**, eine DeprecationWarning zu Starlette/AnyIO. Kontentests nutzen eine temporäre PostgreSQL-Tabelle, Nachmeldetests ein zurückgerolltes Schema. Die HTTPS-Variante im TestClient simuliert den FH-Host lokal.

| Prüfung | Ergebnis | Beleg |
|---|---|---|
| OIDC und Mandant | Lokal signierte Tokens mit fremdem Mandanten führen zu 403, abgelaufene und noch nicht gültige zu 401. | [Benutzer-API](../backend/test_oidc_api.py), [Portal](../backend/test_portal_oidc.py) |
| Administrator und Mitglied | Nur der angemeldete OIDC-Admin verwaltet Konten. Mitglied, Kunde und anonymer Zugriff erhalten dort 403. | [Kontenverwaltung](../backend/test_kundenverwaltung.py) |
| Zwei Kunden | Eigene Daten bleiben getrennt. Zusätzliche Kundennummer ergibt 400, Gesamtabrechnung 403. Sperre, Reset und Passwortwechsel beenden betroffene Sitzungen. Das zweite Konto bleibt aktiv. | [Kundentests](../backend/test_kunden_lokal.py), [Kontenlebenszyklus](../backend/test_kundenverwaltung.py) |
| Neue Sitzungstests | Abgelaufene Sitzung und simulierte falsche Mandantenzuordnung ergeben bei Tag und Jahr jeweils 403 vor dem OctoMesh-Tokenabruf. Abgelaufene Sitzung entfernt. | `test_ungueltige_kundensitzung_stoppt_vor_datenabruf` |
| Neues Zeitfenster im Test | Nach 30 Fehlversuchen über verschiedene Konten liefert die Anmeldung nach 59 Sekunden 429 und nach 60 Sekunden mit gültigen Daten 200. Die Testuhr wird lokal simuliert. | `test_prozesslimit_und_freigabe_nach_einer_minute` |

Für die FH-Abnahme fehlen weiterhin der Test mit freigegebener fremder Identität und der Nachweis der realen OIDC-Mitgliedszuordnung. Ein EG-AA-Kundenkonto ersetzt diese OIDC-Rolle nicht. [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix)

### Dash0

Die Gruppe hat das Dataset `grp-eg-aa` über 24 Stunden manuell geprüft und Screenshots separat gesichert. Sichtbar waren Logs von Backend, Importer und PostgreSQL, Service-Monitoring, Dependency Map, HTTP-Traces und Datenbankabfragen. Der Aufruf `GET /dashboard/api/uebersicht` lieferte **HTTP 200 in 525 ms mit 21 Spans** einschließlich OctoMesh-GraphQL. Damit ist der Nachweis für den eigenen Dienst erbracht. Für M3 bleibt der gemeinsame Ablauf mit Prognose und Testmarkt offen.

| Pod | CPU in Cores | RAM in MiB |
|---|---:|---:|
| Backend | 0,002 | 69,34 |
| Importer | 0,000 | 56,96 |
| PostgreSQL | 0,007 | 31,29 |

Die Werte sind Momentaufnahmen. Die lesende Kubernetes-Prüfung mit VPN bestätigte alle drei Pods mit 1/1 Ready, Running und jeweils null Neustarts. Der PostgreSQL-PVC war gebunden (2 GiB).

**Zwei manuelle Prognoseaufrufe.** Das Backend-Log bestätigte je einmal 503 für GET und POST auf `/dashboard/api/prognose`. Die optionale ConfigMap `eg-aa-partner` fehlte bei der Prüfung. Damit fehlt die konfigurierte Zieladresse. Der [gemeinsame Handler](../backend/main.py) ruft den [Partnerclient](../backend/partner.py) auf, der bei unvollständiger Konfiguration bereits vor der externen Anfrage 503 liefert. Der eingehende Abruf der Tagessummen nutzt einen separaten Zugang.

## Prüfung am 12.12.2026

Prüfbasis `ce94e09` und [laufender FH-Stand](fh-deployment.md#architektur-im-fh-cluster). Der Abruf erfolgte von EG-AA mit dem AIT-Dienstclient. Eine Abnahme durch das Partnerteam ist offen.

| Prüfung | Beobachtung |
|---|---|
| HTTPS und Anmeldestart | `/healthz` am Backend und `/dashboard` am Portal 200. `/auth/login` am Portal 303 zu OctoMesh. Grundabrechnung ohne Sitzung am Portal 404. `/dashboard` und `/readyz` am Backend-Host 404. Persönlicher Login lokal und in FH zuvor vom Team bestätigt. Kein neuer interaktiver Login bei dieser Prüfung. |
| AIT-Zugang | Ohne Token 401. Echtes Token des anderen Clients `eg-aa-api` im selben Mandanten 403. Gültiges `eg-aa-ait` ohne Scope 200. Am 11.12. zusätzlich ungültiges Token 401 und echtes AIT-Token mit Studio-Scopes 403. |
| Grenzen für D = 12.12.2026 | Der Einzelabruf für 11.12. verletzte D−2 und ergab 422. Die gesamte Historie auf einmal überschritt 731 Tage und ergab ebenfalls 422. |
| [HTTPS-Abruf](ait-tagessummen.md#abrufbeispiel) in zwei Fenstern | 02.12.2024–31.12.2025 lieferte 395 Tage, 01.01.–10.12.2026 weitere 343. `incompleteDates` enthielt nur den 06.12.2026. Am 24.10.2026 waren es −476,265 kWh netto. |
| Direkte FH-Datenbankprüfung | 26.684 Zeilen in `tagessummen` über 739 Liefertage. Letzter automatischer Erfolg 11.12. um 20:33 UTC bis 10.12. Die letzten sieben protokollierten Tagesimporte waren erfolgreich. Nur am 06.12. summieren sich die Zähler auf 12 fehlende und 100 ausgeschlossene Werte. In `viertelstunden` stehen 5.184 Zeilen für einen Tag. |
| Referenztag 24.10.2026 | Im lokalen FastAPI-Testclient mit echten OctoMesh-Daten lieferten Health, Readiness, Dashboard-HTML, technische Tagesbilanz sowie Grundabrechnung im Entwicklungsmodus 200. Netto gerundet −476,265 kWh. Von 20 Kundenzeilen hatten 16 berücksichtigte Mengen. 1.536 Intervalle, keine fehlenden oder ausgeschlossenen Werte. Beide Abrechnungsseiten ergaben je 816,124 kWh. Alle sieben Zählpunkthinweise betrafen fehlende Teilnahme. |
| Lokal | 207 Tests bestanden zunächst, die PostgreSQL-Fixture scheiterte bei gestopptem Compose-PostgreSQL (Exit 255). Der Importer lief, Port 8000 war in WSL nicht erreichbar. Die vollständige Suite mit `EG_M4_POSTGRES_TEST=1` bestand anschließend mit **208 Tests** gegen ein temporäres PostgreSQL 16 ohne Projektvolume. Eine Deprecation-Warnung von Starlette/AnyIO. Bash-Syntax beider Skripte und Compose-Konfiguration geprüft. |
| Grenzen des Nachweises | Lokales Bestandsvolume, persönliche Mitgliedszuordnung, echter Fremdmandant, Dash0-Dataset, Partnerlauf und ein FH-Restore wurden nicht neu geprüft. Die 738 ausgelieferten Tage bestätigen die Aggregatabdeckung. Eine lückenlose Einzelwertprüfung des gesamten Archivs steht damit nicht fest. |

## Lokale Ergebnisse

**Lokaler Prüflauf am 04.12.2026.** EG-AA läuft in WSL. Die Abrechnung verwendet historische OctoMesh-Messdaten. Für die Prognose und den Testmarkt laufen lokale Partnerdienste. Die Zugriffsmatrix wird mit lokal signierten Testtokens geprüft. [Teamaufgaben M3](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#aufgaben-nach-meilenstein) · [Kursüberblick M3](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md#meilensteine)

| Prüfung | Beobachtung |
|---|---|
| Grundabrechnung am 24.10.2026 | Erneuter Abruf über die lokale Dashboard-API mit OctoMesh-Daten am 04.12.2026. Für 16 Kunden ergeben sich 816,124 kWh gedeckter Verbrauch (G.03) und 816,124 kWh verteilte Erzeugung (G.01T − P.01T). 1.536 berücksichtigte, 0 fehlende und 0 wegen der Qualität ausgeschlossene Intervalle. |
| Stammdaten und Abrechnung | Die zwei später angelegten Testzählpunkte nehmen an diesem historischen Liefertag nicht teil. Das Dashboard weist sie gesondert aus. Der Abrechnungslauf meldet 0 Zählpunkte ohne Kundenzuordnung. |
| Qualitäten L1 und L2 | Der automatisierte Test berücksichtigt L1/L2 und weist einen L3-Wert als ausgeschlossenen Wert und eine Lücke separat aus. Bei der Erzeugung wird der Überschuss je Viertelstunde abgezogen. |
| AIT-Datenzugriff | HTTP 401 ohne Schlüssel, HTTP 200 mit Testschlüssel am EG-Historienabruf. Für den Liefertag 26.10.2026 reichen die verwendeten Daten bis 24.10.2026 (D−2). |
| Testprognose und Position | Der lokale Auftrag wechselte von `PENDING` zu `DONE`. Der Prognosewert −476,265 kWh erzeugte eine Position über 476,265 kWh Bedarf. Der lokale Testmarkt antwortete mit `OPEN`. Wiederholung lieferte dieselbe Positions-ID. |
| Beispiel Prognose gegen Ist | Für den 26.10.2026 betrug die Ist-Nettoenergie −487,425 kWh. Die Differenz zur lokalen Testprognose war absolut **11,160 kWh**. Dies ist der Fehler eines Beispieltags des Testdienstes. Die Fehlerkennzahl der tatsächlichen AIT-Prognose wird beim FH-Lauf erfasst. |
| EG-AA-Zugriffsmatrix | Signierter lokaler Admin-Token für EG-AA erhält HTTP 200. Ein gültig signierter Testtoken eines fremden Mandanten bekommt HTTP 403, bevor die Datenabfrage startet. Ein Mitglied darf die eigene Messreihe sehen und erhält HTTP 403 für fremde Reihen und die Gesamt-Grundabrechnung. Ein abgelaufener Token wird mit HTTP 401 abgewiesen. |

Die Euro-Vorschau verwendet die aktuell hinterlegten Demosätze. Für M3 belegen die kWh-Summen und Qualitätszähler die Grundabrechnung.

## Lokal wiederholen

1. Das [Dashboard lokal starten](betrieb.md#lokal-starten) und als Admin anmelden. Im Browser den Reiter **Grundabrechnung** öffnen, **24.10.2026** wählen und die Grundabrechnung laden.
2. Im Reiter **Prognose und Handel** das lokale Beispiel **26.10.2026** wählen. Die Prognose anfragen, das Ergebnis abrufen und danach die Position ausdrücklich an den lokalen Testmarkt senden.
3. Im Abschnitt **Prognose und Ist** die prognostizierte Nettoenergie, die gespeicherte Ist-Nettoenergie und **11,160 kWh** absolute Abweichung prüfen. Die zugrunde liegende Ist-Nettoenergie lässt sich in **Tagesbilanz** für den 26.10.2026 aufrufen.
4. Die reproduzierbaren API- und Rollenprüfungen in einem zweiten Ubuntu-Terminal ausführen.

```bash
cd ~/projekte/eg-aa
.venv/bin/python -m pytest -q backend/test_grundabrechnung.py backend/test_oidc_api.py backend/test_ait_tagessummen.py backend/test_partner.py
PYTHONPATH=backend .venv/bin/python -m pytest -q backend/test_portal_oidc.py backend/test_imc_abschluss.py
```

## Rollen- und Dienstprüfung in FH · 07.12.2026

| Prüfung in `grp-eg-aa` | Ergebnis |
|---|---|
| Admin in der separaten Rollen-Demo | EG-Gesamtdaten für den 24.10.2026 verfügbar (HTTP 200). |
| Mitglied in der Rollen-Demo | Eigene Messreihe verfügbar (HTTP 200). Andere Messreihe desselben Mandanten, EG-Gesamtdaten und Grundabrechnung abgewiesen (HTTP 403). |
| Technische Tagessummen am regulären Backend | Ohne Schlüssel HTTP 401, mit dem vorgesehenen Dienstschlüssel HTTP 200. |
| AIT-Historie am regulären Backend | HTTP 503. Die separate Dienstfreigabe ist in FH noch nicht konfiguriert. |

Dieser historische Test verwendete die inzwischen entfernte Demo. Der persönliche Mitgliedstest mit freigegebener FH-Zuordnung bleibt offen.

## Dash0-Nachweis vorbereiten · 07.12.2026

Backend, Rollen-Demo und Importer verwendeten die stabilen Service-Namen `eg-aa-backend`, `eg-aa-dashboard-demo` und `eg-aa-importer`. In den drei damaligen Pods waren der OTLP-Endpunkt und die Python-Instrumentierung injiziert. Nach dem Rollout waren alle drei Deployments bereit.

Der autorisierte GET-Aufruf von `/eg/tagessummen` für den 24.10.2026 lieferte HTTP 200. Der Eintrag ist im Backend-Pod-Log bestätigt. Für den Abgleich in Dash0 das Dataset `grp-eg-aa` und den Service `eg-aa-backend` auswählen. Zeitpunkt 07.12.2026, 20:36:30 Uhr Wien. Mitgesendete Trace-ID `ab3dca8e438468433b19dd26b7a56994`. Das Dataset existiert. Das geprüfte FH-Konto erhält dort `No access`. Der Eingang im Dataset ist damit noch nicht bestätigt.

## FH-AIT-Historienabruf · 07.12.2026

Ein isolierter Testprozess im FH-Backend-Pod verwendete einen kurzlebigen Schlüssel und dieselbe PostgreSQL-Datenbank wie das reguläre Backend. Ohne oder mit falschem Schlüssel lieferte die Route 401, mit dem Testschlüssel 200. Für den Prognosetag 26.10. lieferte sie den gespeicherten Stand vom 24.10.2026 mit −476,265 kWh netto. Die reguläre Route antwortete bei fehlender Partnerfreigabe weiterhin mit 503. Eine Anfrage aus dem AIT-Dienst steht aus. In der vorliegenden AIT-OpenAPI steht nur `http://localhost:8080`. Der IMC-FH-Host ist im Vertrag ein Platzhalter. Ohne bestätigte Marktadresse wurde der IMC-Readiness-Endpunkt nicht aufgerufen.

## Nachweise für den gemeinsamen FH-Lauf

| Aufgabe | Nachweis bei der Abnahme |
|---|---|
| Betrieb | Eigene EG-AA-Anwendung läuft im Namespace `grp-eg-aa`. [Eigener Trace bestätigt](#dash0). Gemeinsamen Ablauf im Testmarkt nachweisen. |
| AIT-Integration | Historienzugriff vom AIT-System aus bestätigen. AIT-Auftrag und Ergebnis zum vereinbarten historischen Liefertag dokumentieren. Datenstand D−2 und die zugehörige Fehlerkennzahl festhalten. |
| Testmarkt | Die Tagesposition aus der erhaltenen Prognose für den vorgegebenen Liefertag senden. Bestätigung mit Menge, Richtung und Positions-ID sichern. Teilnahme von mindestens zwei Gemeinschaften im gemeinsamen Lauf mit der Betreuung koordinieren. |
| Zugriffsmatrix | Mit freigegebenen FH-Testidentitäten erlaubte Rollen und die Ablehnung eines fremden Mandantentokens am eigenen EG-AA-Dienst nachweisen. Datum, Route, Rolle und HTTP-Status erfassen. |

Labor 4b hat einen eigenen Nachweis. Die Meldung echter Testzählpunkte und der Abgleich der Verteilung D+1 folgen nach der Freischaltung des Meldezugangs. [Labor 4b und Meldeablauf](betrieb.md#labor-4b--eigene-messwerte-melden)

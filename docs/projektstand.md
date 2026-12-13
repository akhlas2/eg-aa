# Projektstand und nächste Schritte

[Start](../README.md) · [Architektur](architektur.md) · [Prüfprotokoll](m3-testprotokoll.md) · [Cluster](fh-deployment.md)

**13.12.2026 · Team AA** · Die [Kundenverwaltung und persönliche Energieansicht](fh-deployment.md#kundenkonto-in-fh-testen) laufen lokal und in FH. Der erste persönliche FH-Durchlauf vom Admin bis zum Kundenlogin steht aus. Der Dienstclient kann die historische EG-Bilanz abrufen. Bis zur integrierten M3-Demo fehlt die Kette vom echten AIT-Modell über den gemeinsamen IMC-Testmarkt bis zum nachweisbaren Trace. Die technische Bereitstellung einzelner Komponenten ist keine formale Abnahme.

## Nachweisgrundlage

Bisheriger Nachweis zum Quellstand [ce94e09](https://github.com/akhlas2/eg-aa/tree/ce94e09), automatisierte Tests, lesende Kubernetes- und SQL-Prüfungen und reale HTTPS-Aufrufe. Der [Prüfbericht](m3-testprotokoll.md#prüfung-am-12122026) trennt den aktuellen Stand von früheren Demonstrationen. Für die Aufgaben gilt der [geprüfte FH-Stand f33b111](https://github.com/fhgerald/vsct-lab-studierende/tree/f33b11128770e7d28fa824e86ffaa077a0591038) einschließlich Seiten 00–13 und [Laborbeispiel](https://github.com/fhgerald/vsct-lab-studierende/blob/main/beispiele/tagessummen/README.md). Hinzu kommen die bereitgestellten Teams-Aufträge vom 11.11. und 27.11. sowie der INFRA-Servicekatalog vom 26.11. Neuere Teams-Beschlüsse und formale Bewertungen sind hier nicht belegt.

## Meilensteine

| Auftrag | Stand und Nachweis | Was zur Abnahme fehlt |
|---|---|---|
| M0 · Labor 1–2, Kickoff 16.10. | **Dokumentiert und umgesetzt.** Mandant und Namespace vorhanden. [Fachmodell](architektur.md#fachmodell) umfasst Kunde, Anlage, Zählpunkt, Teilnahme und Tarif. [Klassifikation, DFD und Threat Model](sicherheit.md) berücksichtigen personenbezogene Lastgänge. | Rollenaufteilung und Freigabe mit dem Security-Board belegen. |
| M1 · ca. 06.11. | **Teilweise nachgewiesen.** Eigene Anwendung, Limits, Probes, persönliche Anmeldung und [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix). Historische kind-Übungen siehe unten. | Anmeldung aller Personen, gemeinsame CI/CD-Vorlage und sichtbarer Dash0-Trace fehlen als Nachweis. Das Deployment ist manuell belegt. |
| Labor 3 · Auftrag bis 27.11. | **Fachlich umgesetzt.** Simulierter OctoMesh-Mandant, GraphQL-Lesen, Visualisierung, Deckungsgrad, Überschussquote und [Applikationsdesign](architektur.md). Vier lokale CSV-Dateien enthielten je zwei Zeilen mit `rtId`. Das belegt lokale Zuordnungen. Frühere Abrechnungstests berücksichtigen die geänderten Stammdaten. | Stammdatenänderungen und Teilnahme der neuen Punkte mit Verlauf belegen. Eine aktuelle vollständige Stammdatenprüfung fehlt. |
| M2 · Integration 1 am 20.11. | **EG-Seite live geprüft.** [HTTPS-Tagessummen](ait-tagessummen.md) mit einem Dienstclient je EG, D−2 und L1/L2. Zählpunktprüfung rollenbeschränkt im Portal. Es gibt keinen AIT-Einzelzugriff auf Zählpunkte. | Gemeinsamer Abrufvertrag und Freigabeprotokoll mit AIT. Bedarf eines aggregierten Tagesprofils klären. Die FH verlangt Pflichtrollen, die Ist-Lösung prüft die exakte Client-ID ohne Rollenclaim. Anerkennung mit Security-Board klären. |
| Labor 4a · 27.11. | **Implementiert und getestet.** Tagesbilanz, Verteilungsabgleich und [Lückenanzeige](liefertage.md). Der 24.10.2026 ergibt 146,002 kWh Überschuss minus 622,267 kWh Fehlmenge, also −476,265 kWh netto. | Die Meldung zur offenen Lücke vom 06.12. und deren Behebung nachweisen. Nur die Lehrplattform startet die D+1-Verteilung. |
| Labor 4b · ca. 04.12. | **Pausiert.** Kunde 1004 „Sonnenwerk“, Speicher und zwei `SELF_REPORTED`-Zählpunkte in OctoMesh geprüft. [Registrierung und 960 Messwerte lokal simuliert](betrieb.md#labor-4b--eigene-messwerte-melden). | Adapterhost unter Windows und WSL nicht auflösbar. `MeterReporter` fehlt im geprüften Token. Registrierung, Teilnahme, echte Meldung und D+1-Nachweis stehen aus. |
| M3 · ca. 11.12. | **Teilweise erfüllt.** Grundabrechnung auf OctoMesh-Labordaten, L1/L2, Zugriffstests, lokale Prognose und lokale Position. Echtes Token eines anderen Clients im eigenen Mandanten abgewiesen. [Nachweise](m3-testprotokoll.md) | Reales Mitglied und fremder Mandant, AIT-Prognose mit Fehlerkennzahl, Position mit zweiter EG am Testmarkt, Dash0 und gemeinsame Live-Abnahme. |
| M4 · ca. 22.01.2027 | **Lokal geprüft.** [Marktanteile](schnittstellen.md#marktgeschäfte-in-der-lokalen-abrechnung), Positions-Ist-Abweichung, [L3, Nachmeldung, Tag ohne Erzeugung](betrieb.md#m4-randfälle-lokal-prüfen), [Restore](betrieb.md#postgresql-wiederherstellung-prüfen) und [Ausfall](betrieb.md#postgresql-ausfall-prüfen). | Handel auf vorgegebenen Sommer- und Wintertagen, echte Abrechnung mit Geschäfts-IDs und Preisen, abgestimmte Betriebsnachweise und beauftragtes Fremdaudit mit Bericht. |
| M5 · ca. 29.01.2027 | **Offen.** Bausteine für die Präsentation sind vorhanden. | Gesamtdemo, Security, Observability, Reflexion und Abschlusspräsentation. |

Die Termine mit „ca.“ sind Vorschläge der FH. Der M3-Abnahmetermin ist im Kursüberblick ausdrücklich offen. Die drei Integrationswochen sind KW 47, KW 51 und KW 02. [Zeitplan und Zuständigkeiten](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md) · [EG-Auftrag](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

## Vorführung am 11.12.2026

Die fünf EG-Punkte aus dem Teams-Auftrag vom 27.11. sind durch das [FH-Dashboard und die historische Vorführung](fh-deployment.md#vorführung-und-rückbau-am-11122026), die [lokale Handelssimulation](dashboard.md#prognose-und-handel), das [Applikationsdesign](architektur.md), das [DFD mit STRIDE](sicherheit.md) und die folgende Planung abgedeckt. Das gesonderte Infrastruktur-Update lag bei INFRA. Die befristete Rollen-Demo ist zurückgebaut.

## Nächste Schritte

### P0 · Gemeinsamen Lauf vorbereiten, Integration 2 voraussichtlich 18.12.

- [ ] **EG-AA** · Lokale Compose-Datenbank wieder starten, Importstand und Logs prüfen. Den Partnerlauf mit persönlichem Admin wiederholen. Die isolierte Testsuite validiert das lokale Bestandsvolume nicht.
- [ ] **AIT und Security-Board** · Abruf mit `eg-aa-ait` aus dem Partnersystem bestätigen. Umfang, D−2, Umgang mit Lücken und Anerkennung der Dienstberechtigung protokollieren. Bei Bedarf für aggregierte Profile die Semantik für 92/96/100 Slots vereinbaren.
- [ ] **AIT** · HTTPS-Ziel und Authentifizierung für die Gegenrichtung bestätigen. Auftrag, Modellversion, Datenstand und Fehlermaß (MAE oder MAPE von AIT) sichern. EG-AA prüft das Ergebnis und den Ist-Vergleich. [Prognosevertrag](schnittstellen.md#eg-aa-fragt-eine-prognose-an)
- [ ] **IMC, zweite EG und Betreuung** · Plattformzuordnung, Vertragsversion, EG-UUID, Zugang, historischen Liefertag und Marktschluss festlegen. Der vorliegende Entwurf v0.3.1 belegt die finale Version 1.0 nicht.
- [ ] **EG-AA** · Nach Vertragsbestätigung den derzeit auf lokale Tests begrenzten Positionsversand für den FH-Markt umsetzen. Eine eindeutige Position, Wiederholung, Ablehnung und Ergebnis gemeinsam protokollieren. Erst dann M3 als Ende-zu-Ende-Lauf bewerten.
- [ ] **INFRA** · Zugang zu Dash0 vor dem gemeinsamen Lauf klären. Anfrage und Trace durch die beteiligten Dienste nachweisen. CI/CD-Vorlage sowie PostgreSQL-Netzgrenze mit INFRA prüfen.

### P1 · Parallel bis Integration 3, voraussichtlich 15.01.2027

- [ ] **EG-AA und Betreuung** · 06.12. mit Mandant, Register und Anker über den Kurskanal nachverfolgen. Nach Lieferung erneut importieren und gegen AIT prüfen. Adapterzugang für Labor 4b klären, Meldeschluss und D+1-Nachweis dokumentieren.
- [ ] **Security-Board** · Freigegebenes Mitglied mit Zählpunktzuordnung und fremde Testidentität organisieren. Eigene und fremde Reihe, Adminzugriff, Logout und Logschutz testen. [ASVS-Matrix](asvs-level-1.md)
- [ ] **EG-AA und IMC** · Abgeschlossene Geschäfte zur eigenen Position lesen, Kosten und Erlöse centgenau prüfen, Teilzuteilung und Differenz zum Ist ausweisen. Die neun automatisierten Marktszenarien liegen bei IMC, die Mitgliederzuordnung bei EG-AA.

### P2 · M4 und M5 abschließen

- [ ] Freigegebenen Restore- und Ausfallnachweis mit INFRA planen und dokumentieren. Keinen Störversuch am laufenden FH-Dienst durchführen.
- [ ] Nach Zuweisung durch die Lehrenden das Audit innerhalb des vereinbarten Umfangs durchführen und den Bericht abgeben.
- [ ] Historische Marktläufe, Sicherheitsentscheidungen, Trace, Abrechnung und offene Grenzen in der Abschlussdemo zeigen. Reflexion und Präsentation abschließen.

[Aufgaben AIT](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/09-team-prognose.md) · [Aufgaben IMC](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/10-team-handelsplattform.md) · [Aufgaben INFRA](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/07-team-infrastruktur.md)

## Historische Nachweise

- **Kind-Übungen:** Zwei Replikate, Service-Verteilung, Selbstheilung, Worker-Ausfall, Ressourcenquota und Readiness mit ungültiger Konfiguration wurden lokal geprüft. Das absichtlich fehlerhafte Lehrimage lieferte am Wiener Herbst-Zeitumstellungstag 96 statt 100 Intervalle. Der Rollback stellte den korrekten Zustand wieder her.
- **FH-Lehrdienst:** Deployment, PodSecurity-Anpassung, Service und Port-Forward wurden in `grp-eg-aa` nachgewiesen. Authentifizierte Tagessummen lieferten 200, die Abfrage ohne passenden Schlüssel 401. Nach der früheren DNS-/Ingress-Fehlersuche lieferte der HTTPS-GET auf `/healthz` HTTP/2 200. Der damalige Lehrdienst wurde entfernt.
- **WSL-Netzwerk:** Der VPN-Zugriff funktionierte nach Umstellung auf Mirrored Networking. Ein anschließendes lokales kind-/TLS-Problem wurde durch einen Docker-Desktop-Neustart behoben. Bei einer Wiederholung zuerst prüfen, welche Verbindung tatsächlich ausfällt.

Die ausführlichen Befehle und Prüfprotokolle sind im [technischen Journal in Git](https://github.com/akhlas2/eg-aa/blob/8e7c2cf9e9860562fb6265242fd91697e40e14fe/VSYS_Team_AA_Technische_Dokumentation.md) verfügbar. Der [frühere Dokumentationsstand](https://github.com/akhlas2/eg-aa/tree/8e7c2cf9e9860562fb6265242fd91697e40e14fe) enthält außerdem frühere Projektübersicht, Roadmap und Git-Anleitung.

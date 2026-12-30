# Projektstand und nächste Schritte

[Start](../README.md) · [Architektur](architektur.md) · [Prüfprotokoll](m3-testprotokoll.md) · [Cluster](fh-deployment.md)

**27.12.2026 · Team AA** · [244 Tests im ersten Prüflauf](m3-testprotokoll.md#rollen-und-sitzungen). [Dash0 für EG-AA bestätigt](m3-testprotokoll.md#dash0). Nach dem [ASVS-Abgleich](asvs-level-1.md#prüfprotokoll-vom-27122026) sind 259 Tests bestanden. 40 Kontrollen sind belegt, 16 teilweise, vier delegiert und zehn entfallen. [Backend-Release](fh-deployment.md) Portal und technische API behalten ihre Adressen. Der persönliche FH-Durchlauf vom Admin bis zum Kundenlogin ist noch nicht vollständig protokolliert.

## Nachweisgrundlage

Historischer Nachweis zum Quellstand [ce94e09](https://github.com/akhlas2/eg-aa/tree/ce94e09), automatisierte Tests, lesende Kubernetes- und SQL-Prüfungen und reale HTTPS-Aufrufe. Der [Prüfbericht](m3-testprotokoll.md#prüfung-am-12122026) trennt den aktuellen Stand von früheren Demonstrationen. Für die Aufgaben gilt der [geprüfte FH-Stand f33b111](https://github.com/fhgerald/vsct-lab-studierende/tree/f33b11128770e7d28fa824e86ffaa077a0591038) einschließlich Seiten 00–13 und [Laborbeispiel](https://github.com/fhgerald/vsct-lab-studierende/blob/main/beispiele/tagessummen/README.md). Hinzu kommen die bereitgestellten Teams-Aufträge vom 11.11. und 27.11. sowie der INFRA-Servicekatalog vom 26.11. Neuere Teams-Beschlüsse und formale Bewertungen sind hier nicht belegt.

## Meilensteine

| Auftrag | Stand und Nachweis | Was zur Abnahme fehlt |
|---|---|---|
| M0 · Labor 1–2, Kickoff 16.10. | **Dokumentiert und umgesetzt.** Mandant und Namespace vorhanden. [Fachmodell](architektur.md#fachmodell) umfasst Kunde, Anlage, Zählpunkt, Teilnahme und Tarif. [Klassifikation, DFD und Threat Model](sicherheit.md) berücksichtigen personenbezogene Lastgänge. | Rollenaufteilung und Freigabe mit dem Security-Board belegen. |
| M1 · ca. 06.11. | **Teilweise nachgewiesen.** Eigene Anwendung, Limits, Probes, persönliche Anmeldung und [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix). Historische kind-Übungen siehe unten. | Dash0 für den eigenen Dienst belegt. Anmeldung aller Personen und Nutzung der gemeinsamen Vorlage offen. Rollouts bleiben vorerst manuell. |
| Labor 3 · Auftrag bis 27.11. | **Fachlich umgesetzt.** Simulierter OctoMesh-Mandant, GraphQL-Lesen, Visualisierung, Deckungsgrad, Überschussquote und [Applikationsdesign](architektur.md). Vier lokale CSV-Dateien enthielten je zwei Zeilen mit `rtId`. Das belegt lokale Zuordnungen. Frühere Abrechnungstests berücksichtigen die geänderten Stammdaten. | Stammdatenänderungen und Teilnahme der neuen Punkte mit Verlauf belegen. Eine aktuelle vollständige Stammdatenprüfung fehlt. |
| M2 · Integration 1 am 20.11. | **EG-Seite live geprüft.** [HTTPS-Tagessummen](ait-tagessummen.md) mit einem Dienstclient je EG, D−2 und L1/L2. Zählpunktprüfung rollenbeschränkt im Portal. Es gibt keinen AIT-Einzelzugriff auf Zählpunkte. | Gemeinsamer Abrufvertrag und Freigabeprotokoll mit AIT. Bedarf eines aggregierten Tagesprofils klären. Die FH verlangt Pflichtrollen, die Ist-Lösung prüft die exakte Client-ID ohne Rollenclaim. Anerkennung mit Security-Board klären. |
| Labor 4a · 27.11. | **Implementiert und getestet.** Tagesbilanz, Verteilungsabgleich und [Lückenanzeige](liefertage.md). Der 24.10.2026 ergibt 146,002 kWh Überschuss minus 622,267 kWh Fehlmenge, also −476,265 kWh netto. | Die Meldung zur offenen Lücke vom 06.12. und deren Behebung nachweisen. Nur die Lehrplattform startet die D+1-Verteilung. |
| Labor 4b · ca. 04.12. | **Pausiert.** Kunde 1004 „Sonnenwerk“, Speicher und zwei `SELF_REPORTED`-Zählpunkte in OctoMesh geprüft. [Registrierung und 960 Messwerte lokal simuliert](betrieb.md#labor-4b--eigene-messwerte-melden). | Adapterhost unter Windows und WSL nicht auflösbar. `MeterReporter` fehlt im geprüften Token. Registrierung, Teilnahme, echte Meldung und D+1-Nachweis stehen aus. |
| M3 · ca. 11.12. | **Teilweise erfüllt.** Grundabrechnung auf OctoMesh-Labordaten, L1/L2, Zugriffstests, lokale Prognose und lokale Position. Echtes Token eines anderen Clients im eigenen Mandanten abgewiesen. [Nachweise](m3-testprotokoll.md) | Reales Mitglied und fremder Mandant, AIT-Prognose mit Fehlerkennzahl, Position mit zweiter EG am Testmarkt, gemeinsamer Trace und Live-Abnahme. |
| M4 · ca. 22.01.2027 | **Lokal geprüft.** [Marktanteile](schnittstellen.md#marktgeschäfte-in-der-lokalen-abrechnung), Positions-Ist-Abweichung, [L3, Nachmeldung, Tag ohne Erzeugung](betrieb.md#m4-randfälle-lokal-prüfen), [Restore](betrieb.md#postgresql-wiederherstellung-prüfen) und [Ausfall](betrieb.md#postgresql-ausfall-prüfen). | Handel auf vorgegebenen Sommer- und Wintertagen, echte Abrechnung mit Geschäfts-IDs und Preisen, abgestimmte Betriebsnachweise und beauftragtes Fremdaudit mit Bericht. |
| M5 · ca. 29.01.2027 | **Offen.** Bausteine für die Präsentation sind vorhanden. | Gesamtdemo, Security, Observability, Reflexion und Abschlusspräsentation. |

Die Termine mit „ca.“ sind Vorschläge der FH. Der M3-Abnahmetermin ist im Kursüberblick ausdrücklich offen. Die drei Integrationswochen sind KW 47, KW 51 und KW 02. [Zeitplan und Zuständigkeiten](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md) · [EG-Auftrag](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

## Vorführung am 11.12.2026

Die fünf EG-Punkte aus dem Teams-Auftrag vom 27.11. sind durch das [FH-Dashboard und die historische Vorführung](fh-deployment.md#vorführung-und-rückbau-am-11122026), die [lokale Handelssimulation](dashboard.md#prognose-und-handel), das [Applikationsdesign](architektur.md), das [DFD mit STRIDE](sicherheit.md) und die folgende Planung abgedeckt. Das gesonderte Infrastruktur-Update lag bei INFRA. Die befristete Rollen-Demo ist zurückgebaut.

## Nächste Schritte

### Eigene Anwendung

- [x] [Rollen und Zugriffsregeln](schnittstellen.md#zugriffsmatrix) mit dem Code und den lokalen Tests abgeglichen. Der Kundenlogin bleibt bestehen. Die Abweichung vom INFRA-Katalog ist dokumentiert.
- [x] [Dash0-Grundintegration](m3-testprotokoll.md#dash0) mit einem erfolgreichen Fachaufruf nachgewiesen.
- [x] [ASVS-Matrix](asvs-level-1.md) für alle 39 zuvor offenen oder teilweise belegten Kontrollen abgeglichen.
- [ ] Restnachweise laut Matrix abschließen. Den persönlichen FH-Durchlauf und die autorisierten Rollen- und Mandantentests getrennt belegen.

### Zurückgestellt oder extern abhängig

- **M1** · Manuelle Rollouts beibehalten. Der Nachweis der gemeinsamen Vorlage bleibt offen. Die PostgreSQL-Netzwerkregel mit INFRA abstimmen.
- **Labor** · Stammdatenhistorie, Lücke vom 06.12. und Labor 4b zurückgestellt.
- **M2 bis M4** · AIT und IMC pausiert. Bei Wiederaufnahme Dienstberechtigung und Vertrag bestätigen, Prognose samt Fehlerkennzahl und Position mit zweiter EG nachweisen. Der Positionsversand ist auf lokale Tests begrenzt. Für den gemeinsamen Lauf fehlen der durchgängige Trace und die Übernahme echter Geschäfte in die Abrechnung.
- **M4 und M5** · Lokale Restore- und Ausfallnachweise liegen vor. Weitere Übungen zurückgestellt. Fremdaudit erst nach Zuweisung. Gesamtdemo mit Security, Observability und Reflexion vorbereiten.

[Aufgaben AIT](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/09-team-prognose.md) · [Aufgaben IMC](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/10-team-handelsplattform.md) · [Aufgaben INFRA](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/07-team-infrastruktur.md)

## Historische Nachweise

- **Kind-Übungen:** Zwei Replikate, Service-Verteilung, Selbstheilung, Worker-Ausfall, Ressourcenquota und Readiness mit ungültiger Konfiguration wurden lokal geprüft. Das absichtlich fehlerhafte Lehrimage lieferte am Wiener Herbst-Zeitumstellungstag 96 statt 100 Intervalle. Der Rollback stellte den korrekten Zustand wieder her.
- **FH-Lehrdienst:** Deployment, PodSecurity-Anpassung, Service und Port-Forward wurden in `grp-eg-aa` nachgewiesen. Authentifizierte Tagessummen lieferten 200, die Abfrage ohne passenden Schlüssel 401. Nach der früheren DNS-/Ingress-Fehlersuche lieferte der HTTPS-GET auf `/healthz` HTTP/2 200. Der damalige Lehrdienst wurde entfernt.
- **WSL-Netzwerk:** Der VPN-Zugriff funktionierte nach Umstellung auf Mirrored Networking. Ein anschließendes lokales kind-/TLS-Problem wurde durch einen Docker-Desktop-Neustart behoben. Bei einer Wiederholung zuerst prüfen, welche Verbindung tatsächlich ausfällt.

Die ausführlichen Befehle und Prüfprotokolle sind im [technischen Journal in Git](https://github.com/akhlas2/eg-aa/blob/8e7c2cf9e9860562fb6265242fd91697e40e14fe/VSYS_Team_AA_Technische_Dokumentation.md) verfügbar. Der [frühere Dokumentationsstand](https://github.com/akhlas2/eg-aa/tree/8e7c2cf9e9860562fb6265242fd91697e40e14fe) enthält außerdem frühere Projektübersicht, Roadmap und Git-Anleitung.


## Referenzhandel lokal und im FH-Portal · 28.12.2026

Simons Referenzmarkt ist im lokalen Adminportal getrennt von der Partnersimulation verfügbar.
Der 20.11.2026 ist schreibgeschützt und von der Mitgliederabrechnung ausgeschlossen.
Der Kalender startet mit dem heutigen Wiener Datum. Für offene Tagesmärkte sind vor
Annahmeschluss Einreichung, Änderung und endgültiges Storno nach Bestätigung möglich.
Die Live-Abfrage per GET am 28.12. ergab für beide Novembertermine OPEN, am 20.11. ein
Testangebot über 95 kWh, am 21.11. einen Bedarf über 120 kWh. Für den 28.12.2026
wurde kein Markt gefunden.

Bei SETTLED und PROCESSED lädt die Ansicht beim Aktualisieren Zuteilung und Buchungen.
Geprüfte Ergebnisse werden seit dem 29.12. in PostgreSQL gespeichert.
Die Grundabrechnung bietet für abgeschlossene Positionen außerhalb des Testtags eine separate Mitgliedervorschau nach Messbasis.
Keine automatische Übernahme in Kundenrechnungen. 281 lokale Tests bestanden.
Schreibvorgänge und Abschluss mit simulierten Antworten geprüft. Echter Marktabschluss und persönlicher FH-Admin-Test stehen aus.

FH-Rollout von ca21126 mit fh-referenz-20261228 erfolgreich. Alle drei Pods 1/1,
keine Neustarts. PostgreSQL-PVC erhalten. Das separate FH-Journal ist beschreibbar.
Portal liefert Kalender, Zugriff ohne Sitzung HTTP 403, Health HTTP 200.
GET aus dem Backend-Pod bestätigt EG-Identität und beide Novemberpositionen.
Dash0 meldete beim Python-Prüfprozess einen fehlenden optionalen httpx2-Instrumentor.
Keine neuen Handelsaufträge beim Rollout. [Betrieb](fh-deployment.md#referenzhandel-im-fh-portal).


## Handelsjournal · 29.12.2026

Lokal ist d17290e mit PostgreSQL aktiv. Der einzige SQLite-Auftrag vom 21.11.
stimmt nach dem Commit in allen neun Feldern überein. Beide PostgreSQL-Datenbanken
und die lokale SQLite-Datei wurden gesichert. 281 Tests bestanden. Schreibprobe
mit ROLLBACK in beiden Datenbanken erfolgreich.

Nach Erneuerung des GHCR-Lesezugangs wurden das Manifest und der Digest geprüft.
Der FH-Rollout von fh-handel-pg-20261229 war erfolgreich. Alle drei Pods 1/1,
0 Neustarts. Schreibtest aus dem neuen Backend in allen drei PostgreSQL-Tabellen
mit ROLLBACK erfolgreich. Nach Bestätigung wurden beide lokalen SQLite-Kopien nach erneutem Feldvergleich entfernt.
Die PostgreSQL-Sicherung enthält den übernommenen Auftrag. Das FH-Backend läuft ohne
SQLite-Mount. Der leere Journal-PVC wurde gelöscht, der PostgreSQL-PVC blieb erhalten.
Beide Dashboards antworteten nach der Bereinigung mit HTTP 200.

Portal und Health HTTP 200, Referenzzugriff ohne Sitzung HTTP 403. GET aus FH
bestätigt OPEN für 20.11. (95 kWh Angebot) und 21.11. (120 kWh Bedarf).
Keine Handelsaufträge gesendet. Persönlicher Admin-Test und echter Marktabschluss offen.

## Referenzhandel · Positions-Ist-Vergleich · 30.12.2026

FH-Backend fh-positionsvergleich-20261230 ausgerollt. 49 gezielte Tests bestanden.
Portal liefert die neue Ansicht. Im FH-Pod wurden die gemeldeten Positionen per GET
mit der vollständigen PostgreSQL-Tagesbilanz verglichen (Ist minus Meldung, kWh).

| Liefertag | Meldung | Ist | Differenz |
|---|---:|---:|---:|
| 20.11.2026 | +95 | −600,791 | −695,791 |
| 21.11.2026 | −120 | −604,110 | −484,110 |

Ein Marktabschluss ist für diesen Vergleich nicht erforderlich. Keine Änderungen
an den Positionen. Persönlicher Sichttest im Portal offen. Projekt danach pausiert.

# Projektstand und nächste Schritte

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md)

**Prüfstand 04.12.2026.** Der eigene EG-AA-Dienst läuft lokal in WSL. Die formale FH-Abnahme ist offen.

## Inhaltsverzeichnis

- [Geprüfte Ergebnisse](#geprüfte-ergebnisse)
- [Meilensteine](#meilensteine)
- [Offene Zugänge und Zuständigkeiten](#offene-zugänge-und-zuständigkeiten)
- [FH-Bereitstellung](#fh-bereitstellung)
- [Historische Nachweise](#historische-nachweise)

## Geprüfte Ergebnisse

| Bereich | Ergebnis |
|---|---|
| Eigene Anwendung | [Lokales Dashboard](http://127.0.0.1:8000/dashboard) mit Ist-Bilanz, Energieprofilen, Datenqualität und Kundenauswertung erreichbar. [Rundgang mit Screenshots](dashboard.md) |
| Historie | PostgreSQL enthält **730 vollständige Tage** vom 02.12.2024 bis 01.12.2026. Am jüngsten gespeicherten Liefertag zeigte der Jahresfilter 365 von 365 vollständigen Tagen. |
| OctoMesh-Datenqualität | **16 Zählpunkte, 36 Messreihen**. Vom 24. bis 26.10.2026 waren 36 von 36 Messreihen pro Tag vollständig. Damit ist der Zeitumstellungstag mit 100 Viertelstunden enthalten. |
| Fachliche Referenzbilanz | Am **24.10.2026** betrugen der Verbrauch **1.438,391 kWh**, die Eigendeckung **816,124 kWh**, der Überschuss **146,002 kWh** und die Fehlmenge **622,267 kWh**. Die Ist-Nettoenergie ergibt **−476,265 kWh**. |
| Lokaler AIT-/IMC-Ablauf | EG-Historie vom 24.10.2026, Testprognose für den **26.10.2026**, bestätigte lokale Position über **476,265 kWh Bedarf**. Wiederholung liefert dieselbe Positions-ID. |
| Lokale Rollen-Demo | Admin und Mitglied-Demo im Browser geprüft. Das Demo-Mitglied sah am 23.10.2026 zwei vollständige eigene Messreihen. Eine fremde Reihe und die EG-Gesamtsicht wurden mit HTTP 403 abgewiesen. |
| Tagesprofile und Verteilung | Sechs Liefertage mit gespeicherten Viertelstunden am 04.12.2026 geprüft. Weitere Tage lassen sich bei vollständigen Tagessummen nachladen. Der Verteilungsabgleich ergab bei drei historischen Liefertagen 0,000 kWh Differenz. |
| Tests | **160 Backend-Tests** mit aktiviertem PostgreSQL-Nachmeldetest bestanden. Geprüft sind unter anderem Grundabrechnung, Teilnahme am Liefertag, Dashboard-Zugriff, vertrauliche JSON-Einzelabrufe, eigene IMC-Geschäfte und der Positions-Ist-Vergleich. [M3-Testprotokoll](m3-testprotokoll.md) · [M4-Randfälle](betrieb.md#m4-randfälle-lokal-prüfen) |
| PostgreSQL-Wiederherstellung | Lokale Sicherung in separatem Testcontainer wiederhergestellt. Tagessummen, Viertelstunden, Importstatus und Importprotokoll stimmen zeilen- und prüfsummengenau überein. [Prüfbefehl und Ergebnis](betrieb.md#postgresql-wiederherstellung-prüfen) |
| FH-Vorbereitung | EG-AA-Image lokal gebaut. Manifeste für Backend, Importer, PostgreSQL und optionalen Ingress im bestehenden lokalen kind-Cluster per Dry-Run geprüft. |

Die Ist-Bilanz und die lokale Testprognose sind zwei separate Nachweise. Der Testdienst verwendet für seine Prognose reproduzierbare historische Daten, sodass die Beispielwerte übereinstimmen.

## Meilensteine

| Phase | Erreicht | Offen |
|---|---|---|
| M0 und Labor 1–2 | EG-Mandant, Übungscluster und FH-Teamnamespace identifiziert. [Fachmodell](architektur.md#fachmodell), Datenklassifikation und [STRIDE-Modell v1](sicherheit.md#stride-bedrohungsmodell-v1) dokumentiert. | Einstufung und Rollenkonzept mit dem Security-Board abstimmen. |
| M1 · Betrieb und Rollen | Lehrdienst bereitgestellt. Testbare JWT- und Rollenprüfung im eigenen Backend. | Eigener Fachbackend-Container im FH-Cluster, Browser-Anmeldung und Dienstzugänge |
| M2 · Daten und Qualität | Zählpunktansicht, Deckungsgrad und Überschussquote, PostgreSQL-Historie und geschützte EG-Aggregate für AIT sind lokal verfügbar. Eine eigene Anlage mit Verbrauchs- und Erzeugungszählpunkt ist im EG-Portal angelegt. | Geschützten Zugriff auf Zählpunkte und Aggregate für die jeweils vereinbarte Rolle vorführen. Eigene Stammdaten belegen und die Freigabe des Historienabrufs mit AIT protokollieren. |
| Labor 4a · Tagesbilanz | Tagesbilanz aus OctoMesh-Daten, Viertelstundenprofile und Abgleich G.03 ≈ G.01T − P.01T | Fachlichen Nachweis für die Abnahme bereitstellen |
| Labor 4b · Eigene Zähler | Einen Verbrauchs- und einen Erzeugungszählpunkt im OctoMesh-Portal angelegt. Meldeprogramm im Terminal mit simulierten Adapterantworten getestet. | Adapter-Adresse, `MeterReporter` und Registrierung der vorhandenen Zählpunkte klären. Danach Testwerte per Meldeprogramm senden und D+1 im Portal und im EG-AA-Dashboard abgleichen. |
| M3 · Abrechnung und Tagesposition | Grundabrechnung mit L1/L2 und Kundenverlauf, AIT v1.0 und IMC v0.3.1 mit lokalen Partnerdiensten getestet. Signierter Testtoken eines fremden Mandanten wird mit HTTP 403 abgewiesen. [M3-Testprotokoll](m3-testprotokoll.md) | Gemeinsamer Partnerlauf mit FH-Testmarkt, Zugriffsmatrix mit tatsächlichen FH-Identitäten und Ablauf in Dash0 nachweisen. |
| M4 · Handel in der Abrechnung | Prognose-Ist-Vergleich, Randfälle, Wiederherstellung und Ausfallnachweis lokal geprüft. Abgeschlossene Geschäfte zur eigenen Position werden aus dem lokalen IMC-Testdienst gelesen und centgenau zugeordnet. Für den 26.10.2026 ergibt der Test **66,68 € Einkauf** für **zwölf Verbraucher**. Die bestätigte Position von **−476,265 kWh** weicht um **11,160 kWh** vom gespeicherten Ist ab. [Lokale Marktabrechnung](dashboard.md#lokale-marktabrechnung) · [Ausfallnachweis](betrieb.md#postgresql-ausfall-prüfen) | Gemeinsamen Marktlauf und Betriebsnachweis im FH-Cluster erbringen sowie zugewiesenes Security-Audit durchführen. |
| M5 · Gesamtbetrieb | Reproduzierbarer lokaler Start, automatisierte Tests und Dashboard-Rundgang | FH-Deployment, Dash0, Restore, gemeinsamer Ende-zu-Ende-Test und Abnahme |

[Aufgaben der Energiegemeinschaft](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md) · [Gemeinsame Meilensteine](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md#meilensteine)

## Offene Zugänge und Zuständigkeiten

| Wer kann weiterhelfen? | Was EG-AA für den nächsten Nachweis braucht |
|---|---|
| Laborbetreuung · eigene Zähler | Der OctoMesh-Teamclient konnte beim letzten Anmeldetest ein Token holen. Darin fehlte die Rolle `MeterReporter`. `adapter-eg-aa.machasing.com` war am 05.12. aus WSL über FH-VPN nicht auflösbar. Erreichbare Adapter-Adresse und `MeterReporter`-Client für `eg-aa` anfragen sowie klären, ob die beiden Portal-Zählpunkte am Adapter schon registriert sind. Danach den Zugang lesend prüfen, Viertelstunden-Testwerte für einen offenen Liefertag melden und die endgültige D+1-Verteilung auslesen. [Laboranleitung](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/05-eigene-zaehler.md) |
| Betreuung und Partnerteams · M2 bis M4 | Historischen Liefertag, zuständigen IMC-Testmarkt und zweite EG festlegen. Mit AIT Prognose-Adresse und Dienstzugang für EG-AA sowie umgekehrt den geschützten Abruf unserer Historie klären. Von IMC brauchen wir Marktadresse, Berechtigung und die dort vergebene Gemeinschafts-ID. Im eigenen Backend ist der Positionsversand bislang an den lokalen Testmarkt gebunden. Den Versand für den zugewiesenen FH-Markt noch implementieren und testen. |
| Infra und Security-Board · M1 und M3 | Registry, Deployment-Vorlage, Speicher, Ingress und Dash0-Zugriff für die eigene App abstimmen. Rollen und zugelassene Testidentitäten für die Zugriffsmatrix vereinbaren. Für unseren geplanten Browser-Login kommen Client-Registrierung, Redirect und Token-Konfiguration hinzu. |
| Lehrende · M4 | Für den Auditbericht fehlen die zugewiesene Gemeinschaft, der konkrete Prüfauftrag und der erlaubte Umfang. Die neun automatisierten Marktszenarien liegen beim IMC-Team. EG-AA belegt seine Abrechnung, die drei EG-Randfälle und den Vergleich der eigenen Position mit dem Ist. [Aufgaben IMC](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/10-team-handelsplattform.md#aufgaben-nach-meilenstein) |

**Security-Prüfstand.** Die [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) dokumentiert jede aktuelle Backend-Route. Die Einzelabrufe verwenden JSON-Bodys für Kundennummer und Messreihenkennung. Der lokale Browser- und Log-Nachweis steht in der [ASVS-Level-1-Matrix](asvs-level-1.md). Für den FH-Betrieb bleiben Sitzung, Transport, Rollenmapping und Logs im Zielsystem zu bestätigen. Für M5 bleiben die gemeinsame Vorführung, Security- und Betriebsnachweise, Reflexion und Abschlusspräsentation offen.

## FH-Bereitstellung

Die Manifeste für das **eigene EG-AA-Deployment** in `cloud-lab / grp-eg-aa` sind lokal vorbereitet. Der frühere Lehrdienst ist aus dem Namespace entfernt. Das eigene Backend bezieht Tagessummen direkt aus OctoMesh.

1. Das private Image ist auf GHCR veröffentlicht. Ein Test-Pod hat den Download in `grp-eg-aa` mit `eg-aa-ghcr` bestätigt. Die Standard-StorageClass `local-path` ist per FH-Server-Dry-Run bestätigt.
2. Die drei App-Secrets sind im FH-Namespace angelegt. Sobald INFRA die separate PostgreSQL-NetworkPolicy eingerichtet hat, intern ausrollen, die PVC-Bindung prüfen und die FH-Historie aus OctoMesh nachimportieren.
3. Fachbackend mit dem vereinbarten Sicherheitskontext, Health/Readiness und Logs im Zielnamespace prüfen. Die Benutzer- und Dienstzugänge getrennt absichern.
4. Mit INFRA die OIDC-Client-ID, Redirect-URIs, Issuer/JWKS, Audience, Rollen und die Zählpunktzuordnung verifizieren. Danach den Browser- und Benutzerzugriff im FH-Cluster testen.
5. Für den gemeinsamen Partnerlauf AIT- und IMC-URLs sowie Dienstberechtigungen abstimmen. Den geschützten Historienabruf, die Prognose und die freigegebene Marktposition als zusammenhängenden Test ausführen.

[FH-Bereitstellungsplan](fh-deployment.md) · [Betriebsanleitung](betrieb.md#container-und-kubernetes) · [Verträge und Zugriffe](schnittstellen.md)

## Historische Nachweise

- **Kind-Übungen:** Zwei Replikate, Service-Verteilung, Selbstheilung, Worker-Ausfall, Ressourcenquota und Readiness mit ungültiger Konfiguration wurden lokal geprüft. Das absichtlich fehlerhafte Lehrimage lieferte am Wiener Herbst-Zeitumstellungstag 96 statt 100 Intervalle. Der Rollback stellte den korrekten Zustand wieder her.
- **FH-Lehrdienst:** Deployment, PodSecurity-Anpassung, Service und Port-Forward wurden in `grp-eg-aa` nachgewiesen. Authentifizierte Tagessummen lieferten 200, die Abfrage ohne passenden Schlüssel 401. Nach der früheren DNS-/Ingress-Fehlersuche lieferte der HTTPS-GET auf `/healthz` HTTP/2 200. Der FH-Referenzdienst ist eine eigene Anwendung mit eigener Laufzeitkonfiguration.
- **WSL-Netzwerk:** Der VPN-Zugriff funktionierte nach Umstellung auf Mirrored Networking. Ein anschließendes lokales kind-/TLS-Problem wurde durch einen Docker-Desktop-Neustart behoben. Bei einer Wiederholung zuerst prüfen, welche Verbindung tatsächlich ausfällt.

Die ausführlichen Befehle und Prüfprotokolle sind im [technischen Journal in Git](https://github.com/akhlas2/eg-aa/blob/8e7c2cf9e9860562fb6265242fd91697e40e14fe/VSYS_Team_AA_Technische_Dokumentation.md) verfügbar. Der [frühere Dokumentationsstand](https://github.com/akhlas2/eg-aa/tree/8e7c2cf9e9860562fb6265242fd91697e40e14fe) enthält außerdem frühere Projektübersicht, Roadmap und Git-Anleitung.

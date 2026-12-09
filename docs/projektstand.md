# Projektstand und nächste Schritte

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md)

**Prüfstand 09.12.2026.** EG-AA lässt sich lokal in WSL starten und läuft im FH-Namespace `grp-eg-aa`. Öffentlich ist ausschließlich der Health-Check erreichbar. Die formale FH-Abnahme ist offen.

## Inhaltsverzeichnis

- [Nächste Schritte](#nächste-schritte)
- [Vorführung am 11.12.2026](#vorführung-am-11122026)
- [Bewusst zurückgestellt](#bewusst-zurückgestellt)
- [Geprüfte Ergebnisse](#geprüfte-ergebnisse)
- [Meilensteine](#meilensteine)
- [Offene Zugänge und Zuständigkeiten](#offene-zugänge-und-zuständigkeiten)
- [FH-Bereitstellung](#fh-bereitstellung)
- [Historische Nachweise](#historische-nachweise)

## Nächste Schritte

| Aufgabe | Geprüft oder vorbereitet | Was für den nächsten Nachweis fehlt |
|---|---|---|
| **Vorführung am 11.12.** | Die FH-Demo zeigt Admin- und Mitgliedsrechte mit OctoMesh-Daten. Applikationsdesign, DFD, STRIDE-Modell und lokale Handelssimulation sind vorzeigbar. | Vorführung mit dem Liefertag 24.10. für Bilanz und Rollen sowie mit dem 26.10. für den lokalen Handel durchgehen. [FH-Zugang](fh-deployment.md#dashboard-für-die-vorführung-öffnen) · [Vorführablauf](m3-testprotokoll.md#lokal-wiederholen) |
| **Dash0** | Stabile Service-Namen im FH-Cluster gesetzt. Testanfrage lieferte HTTP 200 und steht im Pod-Log. | Das Dataset `grp-eg-aa` existiert. Das geprüfte FH-Konto hat dort noch keinen Lesezugriff. Nach Freischaltung Log und Trace im Dataset bestätigen. [Testanfrage und Trace-ID](m3-testprotokoll.md#dash0-nachweis-vorbereiten--07122026) |
| **AIT- und IMC-Partnerlauf** | AIT-Historienabruf mit Testschlüssel aus der FH-Datenbank geprüft. Ausgehende AIT-Prognose und IMC-Testmarkt sind lokal durchgespielt. Optionale Partner-Referenzen im FH-Manifest vorbereitet und per Server-Dry-Run geprüft. Sie sind im laufenden Backend noch nicht aktiv. | Freigabe und erreichbarer EG-AA-Endpunkt für AIT, bestätigte AIT-/IMC-HTTPS-Ziele und Dienstzugänge, IMC-EG-ID und abgestimmter Liefertag. Positionsversand für den zugewiesenen FH-Testmarkt umsetzen und gemeinsam testen. [Partnerkonfiguration](schnittstellen.md#partnerzugänge-im-fh-cluster-vorbereiten) |
| **Anmeldung und Netzgrenzen** | Reguläres Backend und separate FH-Rollen-Demo laufen. Demo-Mitgliedsrechte und technischer Dienstschlüssel im FH-Cluster sind geprüft. | INFRA/Security-Board bestätigen die OIDC-Registrierung und freigegebene Testrollen. INFRA muss die PostgreSQL-NetworkPolicy einrichten. Der öffentliche Health-Check hat eine geprüfte HTTPS-Adresse. Für das Dashboard fehlen persönlicher Browser-Login und der Test mit echten FH-Rollen. [FH-Nachweise und offene Punkte](fh-deployment.md#nachweise-und-offene-punkte) |
| **Stammdaten und Labor 4b** | Neue Kunden und Zählpunkte bleiben bei fehlenden Werten sichtbar. Teilnahme wird pro Liefertag geprüft. Das separate Meldeprogramm ist lokal getestet. | Die Prüfung neuer Verteilungswerte bleibt zurückgestellt. Für den separaten Labor-4b-Auftrag fehlen bestätigte Adapteradresse und `MeterReporter`-Zugang. [Meldeablauf](betrieb.md#labor-4b--eigene-messwerte-melden) |

## Vorführung am 11.12.2026

| Anforderung aus Teams | Vorzeigbarer Stand |
| --- | --- |
| Laufendes Dashboard im FH-Kubernetes | Interne Rollen-Demo per Port-Forward. Für Bilanz und Rollen den **24.10.2026** wählen. Eigene Messreihe des Demo-Mitglieds und abgewiesenen Fremdzugriff anhand des [M3-Testprotokolls](m3-testprotokoll.md) zeigen. Für den Umgang mit fehlenden Messwerten eignet sich der [geprüfte 06.12.](liefertage.md#nachweis-im-dezember), solange die Lücke noch besteht. |
| Lokale Simulation der Handelsplattform-Anbindung | Docker Desktop und den [lokalen Start](betrieb.md#lokal-starten) verwenden. Mit **26.10.2026** AIT-Testprognose aus Historie bis 24.10., IMC-Testposition, Testabschluss und Marktabrechnung zeigen. |
| Applikationsdesign | [Architektur und Fachmodell](architektur.md) mit Umgebungen und Datenflüssen öffnen. |
| DFD und Threat Model der eigenen EG | [DFD mit Vertrauensgrenzen](sicherheit.md#datenflussdiagramm-dfd-mit-vertrauensgrenzen) und [STRIDE-Modell](sicherheit.md#stride-bedrohungsmodell-v1) zeigen. |
| Vorläufige Planung | Die [nächsten Schritte](#nächste-schritte) und [Zuständigkeiten](#offene-zugänge-und-zuständigkeiten) dieses Dokuments verwenden. |

Das gesonderte Infrastruktur-Update kommt vom Infra-Team. Für die eigene Vorführung ist der interne Zugriff auf die Rollen-Demo bereits geprüft. Die formale Abnahme und der gemeinsame Partnerlauf stehen aus. [Aufgaben Team EG](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

## Bewusst zurückgestellt

- Der öffentliche Ingress bleibt bei `/healthz`. Die Freigabe des regulären Dashboards hängt von OctoMesh-OIDC und dem Nachweis mit tatsächlichen FH-Rollen ab. Öffentliche Partnerpfade hängen von bestätigten Dienstidentitäten und dem freigegebenen Datenumfang ab. Die Rollen-Demo bleibt intern.
- Der FH-Rollout der vorbereiteten AIT-/IMC-Referenzen folgt mit bestätigten Zielen und Zugangsdaten. Die lokale Simulation und der isolierte AIT-Abruf im FH-Cluster sind als getrennte Nachweise dokumentiert.
- Die weitere Prüfung neuer Verteilungswerte bleibt offen und ist für die Vorführung kein Wartepunkt. EG-AA erzeugt keine Ersatzwerte und stößt die offizielle Verteilung nicht an. Für den Labor-4b-Meldeversuch fehlen bestätigter Adapter und `MeterReporter`. [Liefertage und Nachimport](liefertage.md)
- Eine eigene CI/CD- oder Infrastrukturvorlage wurde für die Vorführung zurückgestellt. Den belegten manuellen Betrieb beibehalten, bis die gemeinsame Vorlage und die Rahmenbedingungen des Infra-Teams bestätigt sind. Der Service-Katalog nennt geplante Termine, die aktuelle Verfügbarkeit muss im Kurskanal bestätigt werden.

## Geprüfte Ergebnisse

[Zeitplan, vorläufige Rohmengen und FH-Prüfung der Liefertage](liefertage.md)

| Bereich | Ergebnis |
|---|---|
| Eigene Anwendung | [Lokales Dashboard](http://127.0.0.1:8000/dashboard) mit Ist-Bilanz, Energieprofilen, Datenqualität und Kundenauswertung erreichbar. [Rundgang mit Screenshots](dashboard.md) |
| Historie | Im FH-Speicher waren am 09.12.2026 alle **736 Tage** vom 02.12.2024 bis 07.12.2026 vorhanden. **735 Tage** sind vollständig. Am 06.12. fehlen nachweislich zwölf Viertelstundenwerte aus OctoMesh. [Importprüfstand](fh-deployment.md#messdaten-und-importstand-am-09122026) |
| OctoMesh-Datenqualität | Für den historischen Prüfzeitraum 24.–26.10.2026 nahmen 16 Zählpunkte mit 36 Messreihen teil. Alle erwarteten Reihen waren vollständig. Damit ist der Zeitumstellungstag mit 100 Viertelstunden enthalten. |
| Fachliche Referenzbilanz | Am **24.10.2026** betrugen der Verbrauch **1.438,391 kWh**, die Eigendeckung **816,124 kWh**, der Überschuss **146,002 kWh** und die Fehlmenge **622,267 kWh**. Die Ist-Nettoenergie ergibt **−476,265 kWh**. |
| Lokaler AIT-/IMC-Ablauf | EG-Historie vom 24.10.2026, Testprognose für den **26.10.2026**, bestätigte lokale Position über **476,265 kWh Bedarf**. Wiederholung liefert dieselbe Positions-ID. |
| Rollen-Demo | Lokal und im FH-Cluster geprüft. Für die eigene Messreihe erhielt das FH-Demo-Mitglied HTTP 200. Für eine andere Messreihe, die EG-Gesamtsicht und die Grundabrechnung erhielt es HTTP 403. |
| Tagesprofile und Verteilung | Sechs Liefertage mit gespeicherten Viertelstunden am 04.12.2026 geprüft. Weitere Tage lassen sich bei vollständigen Tagessummen nachladen. Der Verteilungsabgleich ergab bei drei historischen Liefertagen 0,000 kWh Differenz. |
| Tests | **171 Backend-Tests** mit aktiviertem PostgreSQL-Nachmeldetest bestanden. Geprüft sind unter anderem Grundabrechnung, Teilnahme am Liefertag, Dashboard-Zugriff, vertrauliche JSON-Einzelabrufe, eigene IMC-Geschäfte und der Positions-Ist-Vergleich. [M3-Testprotokoll](m3-testprotokoll.md) · [M4-Randfälle](betrieb.md#m4-randfälle-lokal-prüfen) |
| PostgreSQL-Wiederherstellung | Lokale Sicherung in separatem Testcontainer wiederhergestellt. Tagessummen, Viertelstunden, Importstatus und Importprotokoll stimmen zeilen- und prüfsummengenau überein. [Prüfbefehl und Ergebnis](betrieb.md#postgresql-wiederherstellung-prüfen) |
| FH-Betrieb | Reguläres Backend, separate Rollen-Demo, Importer und PostgreSQL laufen. Der tägliche FH-Import und die Wiederholung unvollständiger Liefertage sind im Importprotokoll nachgewiesen. Das reguläre Dashboard und die Rollen-Demo sind per Port-Forward erreichbar. Der [öffentliche Health-Check](fh-deployment.md#öffentlicher-health-check) liefert HTTPS 200 und HTTP 308. |

Die Ist-Bilanz und die lokale Testprognose sind zwei separate Nachweise. Der Testdienst verwendet für seine Prognose reproduzierbare historische Daten, sodass die Beispielwerte übereinstimmen.

## Meilensteine

| Phase | Erreicht | Offen |
|---|---|---|
| M0 und Labor 1–2 | EG-Mandant, Übungscluster und FH-Teamnamespace identifiziert. [Fachmodell](architektur.md#fachmodell), Datenklassifikation und [STRIDE-Modell v1](sicherheit.md#stride-bedrohungsmodell-v1) dokumentiert. | Einstufung und Rollenkonzept mit dem Security-Board abstimmen. |
| M1 · Betrieb und Rollen | Eigener Dienst im FH-Cluster vorhanden. Rollenvorschlag und JWT-/Rollenprüfung sind im Backend dokumentiert und lokal getestet. | Mit dem Security-Board Rollen für Personen, Dienste und Clients abstimmen. Einsatz der gemeinsamen Deploy-Vorlage und Sichtbarkeit in Dash0 nachweisen. |
| M2 · Daten und Qualität | Eigene Stammdaten in OctoMesh, Dashboard mit Kennzahlen und AIT-Historienroute `GET /ait/v1/tagessummen` mit separat geprüftem Dienstschlüssel. | Mit AIT Umfang der freigegebenen Zählpunkt-/Tagesprofildaten und die akzeptierte Dienstidentität bestätigen. Erlaubten und abgewiesenen Abruf im FH-Cluster testen und die Freigabe protokollieren. |
| Labor 4a · Tagesbilanz | Tagesbilanz aus OctoMesh-Daten, Viertelstundenprofile und Abgleich G.03 ≈ G.01T − P.01T | Fachlichen Nachweis für die Abnahme bereitstellen |
| Labor 4b · Eigene Zähler | Einen Verbrauchs- und einen Erzeugungszählpunkt im OctoMesh-Portal angelegt. Meldeprogramm im Terminal mit simulierten Adapterantworten getestet. | Adapter-Adresse, `MeterReporter` und Registrierung der vorhandenen Zählpunkte klären. Danach Testwerte per Meldeprogramm senden und D+1 im Portal und im EG-AA-Dashboard abgleichen. |
| M3 · Abrechnung und Tagesposition | Grundabrechnung mit L1/L2 und Kundenverlauf, AIT v1.0 und IMC v0.3.1 mit lokalen Partnerdiensten getestet. Signierter Testtoken eines fremden Mandanten wird mit HTTP 403 abgewiesen. [M3-Testprotokoll](m3-testprotokoll.md) | Gemeinsamer Partnerlauf mit FH-Testmarkt, Zugriffsmatrix mit tatsächlichen FH-Identitäten und Ablauf im Dash0-Dataset nachweisen. |
| M4 · Handel in der Abrechnung | Prognose-Ist-Vergleich, Randfälle, Wiederherstellung und Ausfallnachweis lokal geprüft. Abgeschlossene Geschäfte zur eigenen Position werden aus dem lokalen IMC-Testdienst gelesen und centgenau zugeordnet. Für den 26.10.2026 ergibt der Test **66,68 € Einkauf** für **zwölf Verbraucher**. Die bestätigte Position von **−476,265 kWh** weicht um **11,160 kWh** vom gespeicherten Ist ab. [Lokale Marktabrechnung](dashboard.md#lokale-marktabrechnung) · [Ausfallnachweis](betrieb.md#postgresql-ausfall-prüfen) | Gemeinsamen Marktlauf und Betriebsnachweis im FH-Cluster erbringen sowie zugewiesenes Security-Audit durchführen. |
| M5 · Gesamtbetrieb | Reproduzierbarer lokaler Start, automatisierte Tests und interner FH-Betrieb | Gemeinsame Ende-zu-Ende-Demo mit Security und Observability, Reflexion und Abschlusspräsentation. |

[Aufgaben der Energiegemeinschaft](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md) · [Gemeinsame Meilensteine](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md#meilensteine)

## Offene Zugänge und Zuständigkeiten

| Wer kann weiterhelfen? | Was EG-AA für den nächsten Nachweis braucht |
|---|---|
| Laborbetreuung · eigene Zähler | Beim Anmeldetest konnte der OctoMesh-Teamclient ein Token holen. Darin fehlte die Rolle `MeterReporter`. Der Labor-Adapter war bei der letzten dokumentierten DNS-Prüfung aus WSL nicht auflösbar. Erreichbare Adapter-Adresse und `MeterReporter`-Client für `eg-aa` anfragen sowie klären, ob die beiden Portal-Zählpunkte am Adapter schon registriert sind. Danach den Zugang lesend prüfen, Viertelstunden-Testwerte für einen offenen Liefertag melden und die endgültige D+1-Verteilung auslesen. [Laboranleitung](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/05-eigene-zaehler.md) |
| Betreuung und Partnerteams · M2 bis M4 | Historischen Liefertag, zuständigen IMC-Testmarkt und zweite EG festlegen. Mit AIT Prognose-Adresse und Dienstzugang für EG-AA sowie umgekehrt den geschützten Abruf unserer Historie klären. Von IMC brauchen wir Marktadresse, Berechtigung und die dort vergebene Gemeinschafts-ID. Im eigenen Backend ist der Positionsversand bislang an den lokalen Testmarkt gebunden. Den Versand für den zugewiesenen FH-Markt noch implementieren und testen. |
| Infra und Security-Board · M1 und M3 | Deployment-Vorlage, PostgreSQL-Netzwerkregel, Authentifizierung für eine spätere Erweiterung des Ingress und Dash0-Lesezugriff für das Gruppendataset abstimmen. Rollen und zugelassene Testidentitäten für die Zugriffsmatrix vereinbaren. Für unseren geplanten Browser-Login kommen Client-Registrierung, Redirect und Token-Konfiguration hinzu. |
| Lehrende · M4 | Für den Auditbericht fehlen die zugewiesene Gemeinschaft, der konkrete Prüfauftrag und der erlaubte Umfang. Die neun automatisierten Marktszenarien liegen beim IMC-Team. EG-AA belegt seine Abrechnung, die drei EG-Randfälle und den Vergleich der eigenen Position mit dem Ist. [Aufgaben IMC](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/10-team-handelsplattform.md#aufgaben-nach-meilenstein) |

**Security-Prüfstand.** Die [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) dokumentiert jede aktuelle Backend-Route. Die Einzelabrufe verwenden JSON-Bodys für Kundennummer und Messreihenkennung. Der lokale Browser- und Log-Nachweis steht in der [ASVS-Level-1-Matrix](asvs-level-1.md). Für den FH-Betrieb bleiben Sitzung, Transport, Rollenmapping und Logs im Zielsystem zu bestätigen. Für M5 bleiben die gemeinsame Vorführung, Security- und Betriebsnachweise, Reflexion und Abschlusspräsentation offen.

## FH-Bereitstellung

Das eigene EG-AA-Deployment läuft intern in `cloud-lab / grp-eg-aa`. Backend, Rollen-Demo und Importer nutzen das private Image `fh-liefertage-e343014fab`. Der Funktionsstand ist Commit `a8ab667`. Der PostgreSQL-Speicher ist gebunden. Die Rollen-Demo steht separat per Port-Forward bereit. Beim regulären Dashboard ist die Browser-Anmeldung offen. Der FH-Ingress veröffentlicht ausschließlich `/healthz`. Der Browser-Test ohne FH-VPN und die internen Port-Forwards waren erfolgreich. Beim Abgleich am 09.12. stimmte der Ingress mit dem Manifest überein. Die bereits vorbereiteten optionalen AIT-/IMC-Verweise sind die verbleibende Abweichung im internen Kustomize-Set. [Betriebsnachweis und Befehle](fh-deployment.md#öffentlicher-health-check)

1. Lokalen AIT-/IMC-Ablauf und Backend-Zugriffsmatrix für die Vorführung vorbereiten. Testprotokoll nach Route, Rolle oder Client, erwarteter Entscheidung und HTTP-Status führen.
2. AIT-Dienstzugang und Datenumfang bestätigen, dann den gemeinsamen Marktlauf mit AIT, IMC und Betreuung planen. Für die FH-Zugriffsmatrix freigegebene Testidentitäten beim Security-Board erfragen.
3. NetworkPolicy für PostgreSQL durch INFRA einrichten lassen. Dash0-Nachweis und Browser-Login weiter vorbereiten. Hostname, TLS und HTTPS-Umleitung sind für den Health-Check geprüft. Der geschützte API-Nachweis kann unabhängig von einer Dashboard-Anmeldeseite geplant werden. Die Betreuung entscheidet, was für die FH-Vorführung akzeptiert wird.

[FH-Bereitstellungsplan](fh-deployment.md) · [Betriebsanleitung](betrieb.md#container-und-kubernetes) · [Verträge und Zugriffe](schnittstellen.md)

## Historische Nachweise

- **Kind-Übungen:** Zwei Replikate, Service-Verteilung, Selbstheilung, Worker-Ausfall, Ressourcenquota und Readiness mit ungültiger Konfiguration wurden lokal geprüft. Das absichtlich fehlerhafte Lehrimage lieferte am Wiener Herbst-Zeitumstellungstag 96 statt 100 Intervalle. Der Rollback stellte den korrekten Zustand wieder her.
- **FH-Lehrdienst:** Deployment, PodSecurity-Anpassung, Service und Port-Forward wurden in `grp-eg-aa` nachgewiesen. Authentifizierte Tagessummen lieferten 200, die Abfrage ohne passenden Schlüssel 401. Nach der früheren DNS-/Ingress-Fehlersuche lieferte der HTTPS-GET auf `/healthz` HTTP/2 200. Der FH-Referenzdienst ist eine eigene Anwendung mit eigener Laufzeitkonfiguration.
- **WSL-Netzwerk:** Der VPN-Zugriff funktionierte nach Umstellung auf Mirrored Networking. Ein anschließendes lokales kind-/TLS-Problem wurde durch einen Docker-Desktop-Neustart behoben. Bei einer Wiederholung zuerst prüfen, welche Verbindung tatsächlich ausfällt.

Die ausführlichen Befehle und Prüfprotokolle sind im [technischen Journal in Git](https://github.com/akhlas2/eg-aa/blob/8e7c2cf9e9860562fb6265242fd91697e40e14fe/VSYS_Team_AA_Technische_Dokumentation.md) verfügbar. Der [frühere Dokumentationsstand](https://github.com/akhlas2/eg-aa/tree/8e7c2cf9e9860562fb6265242fd91697e40e14fe) enthält außerdem frühere Projektübersicht, Roadmap und Git-Anleitung.

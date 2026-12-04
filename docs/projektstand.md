# Projektstand und nächste Schritte

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md)

**Prüfstand 04.12.2026.** Der eigene EG-AA-Dienst läuft lokal in WSL. Die formale FH-Abnahme ist offen.

## Inhaltsverzeichnis

- [Geprüfte Ergebnisse](#geprüfte-ergebnisse)
- [Meilensteine](#meilensteine)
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
| Tests | **116 Backend-Tests** bestanden. Die Fälle umfassen Zeitgrenzen, Import, Verteilungsabgleich, Grundabrechnung, Dashboard-Zugriff, signierte Testtokens, OpenAPI und die Partner-Clients. [M3-Testprotokoll](m3-testprotokoll.md) |
| FH-Vorbereitung | EG-AA-Image lokal gebaut. Manifeste für Backend, Importer, PostgreSQL und optionalen Ingress im bestehenden lokalen kind-Cluster per Dry-Run geprüft. |

Die Ist-Bilanz und die lokale Testprognose sind zwei separate Nachweise. Der Testdienst verwendet für seine Prognose reproduzierbare historische Daten, sodass die Beispielwerte übereinstimmen.

## Meilensteine

| Phase | Erreicht | Offen |
|---|---|---|
| M0 · Grundlagen | EG-Mandant, Übungscluster und FH-Teamnamespace identifiziert | Fachmodell und formale Nachweise vervollständigen |
| M1 · Betrieb und Rollen | Lehrdienst bereitgestellt. Testbare JWT- und Rollenprüfung im eigenen Backend. | Eigener Fachbackend-Container im FH-Cluster, Browser-Anmeldung und Dienstzugänge |
| M2 · Daten und Qualität | Tages- und Zeitraumprüfung, PostgreSQL-Historie und eigene geschützte AIT-Datenroute lokal geprüft | AIT-Dienstberechtigung und Freigabeprotokoll mit dem Partnerteam, eigene Stammdaten nachweisen |
| Labor 4a · Tagesbilanz | Tagesbilanz aus OctoMesh-Daten, Viertelstundenprofile und Abgleich G.03 ≈ G.01T − P.01T | Fachlichen Nachweis für die Abnahme bereitstellen |
| Labor 4b · Eigene Zähler | Speicherplan, Zugangsprüfung und Meldeablauf mit simulierten Adapterantworten getestet | Freigeschalteten `MeterReporter`, Adapter-Adresse und Testnummern klären. Anschließend melden und die Verteilung D+1 im eigenen Mandanten nachweisen. |
| M3 · Abrechnung und Tagesposition | Grundabrechnung mit L1/L2 und Kundenverlauf, AIT v1.0 und IMC v0.3.1 mit lokalen Partnerdiensten getestet. Signierter Testtoken eines fremden Mandanten wird mit HTTP 403 abgewiesen. [M3-Testprotokoll](m3-testprotokoll.md) | Gemeinsamer Partnerlauf mit FH-Testmarkt, Zugriffsmatrix mit tatsächlichen FH-Identitäten und Ablauf in Dash0 nachweisen. |
| M4 · Handel in der Abrechnung | Grundabrechnung und Ist-Tagesbilanz stehen als Grundlage zur Verfügung. | Marktgeschäfte zuordnen und abrechnen, Position mit Ist vergleichen, vorgeschriebene Randfälle belegen und zugewiesenes Security-Audit durchführen. |
| M5 · Gesamtbetrieb | Reproduzierbarer lokaler Start, automatisierte Tests und Dashboard-Rundgang | FH-Deployment, Dash0, Restore, gemeinsamer Ende-zu-Ende-Test und Abnahme |

[Aufgaben der Energiegemeinschaft im Kursprojekt](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

## FH-Bereitstellung

Die Manifeste für das **eigene EG-AA-Deployment** in `cloud-lab / grp-eg-aa` sind lokal vorbereitet. Der frühere Lehrdienst ist aus dem Namespace entfernt. Das eigene Backend bezieht Tagessummen direkt aus OctoMesh.

1. Mit INFRA die zugelassene Registry, Namenskonventionen, Ingress, Secret-Provisionierung und Speicheroptionen abgleichen.
2. Die geprüften Manifeste mit dem freigegebenen Image und der Speicherklasse konfigurieren. Die FH-Historie nach der Bereitstellung aus OctoMesh nachimportieren.
3. Fachbackend mit dem vereinbarten Sicherheitskontext, Health/Readiness und Logs im Zielnamespace prüfen. Die Benutzer- und Dienstzugänge getrennt absichern.
4. Mit INFRA die OIDC-Client-ID, Redirect-URIs, Issuer/JWKS, Audience, Rollen und die Zählpunktzuordnung verifizieren. Danach den Browser- und Benutzerzugriff im FH-Cluster testen.
5. Für den gemeinsamen Partnerlauf AIT- und IMC-URLs sowie Dienstberechtigungen abstimmen. Den geschützten Historienabruf, die Prognose und die freigegebene Marktposition als zusammenhängenden Test ausführen.

[FH-Bereitstellungsplan](fh-deployment.md) · [Betriebsanleitung](betrieb.md#container-und-kubernetes) · [Verträge und Zugriffe](schnittstellen.md)

## Historische Nachweise

- **Kind-Übungen:** Zwei Replikate, Service-Verteilung, Selbstheilung, Worker-Ausfall, Ressourcenquota und Readiness mit ungültiger Konfiguration wurden lokal geprüft. Das absichtlich fehlerhafte Lehrimage lieferte am Wiener Herbst-Zeitumstellungstag 96 statt 100 Intervalle. Der Rollback stellte den korrekten Zustand wieder her.
- **FH-Lehrdienst:** Deployment, PodSecurity-Anpassung, Service und Port-Forward wurden in `grp-eg-aa` nachgewiesen. Authentifizierte Tagessummen lieferten 200, die Abfrage ohne passenden Schlüssel 401. Nach der früheren DNS-/Ingress-Fehlersuche lieferte der HTTPS-GET auf `/healthz` HTTP/2 200. Der FH-Referenzdienst ist eine eigene Anwendung mit eigener Laufzeitkonfiguration.
- **WSL-Netzwerk:** Der VPN-Zugriff funktionierte nach Umstellung auf Mirrored Networking. Ein anschließendes lokales kind-/TLS-Problem wurde durch einen Docker-Desktop-Neustart behoben. Bei einer Wiederholung zuerst prüfen, welche Verbindung tatsächlich ausfällt.

Die ausführlichen Befehle und Prüfprotokolle sind im [technischen Journal in Git](https://github.com/akhlas2/eg-aa/blob/8e7c2cf9e9860562fb6265242fd91697e40e14fe/VSYS_Team_AA_Technische_Dokumentation.md) verfügbar. Der [frühere Dokumentationsstand](https://github.com/akhlas2/eg-aa/tree/8e7c2cf9e9860562fb6265242fd91697e40e14fe) enthält außerdem frühere Projektübersicht, Roadmap und Git-Anleitung.

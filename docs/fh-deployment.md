# FH-Bereitstellung und Vorführung

[Start](../README.md) · [Betrieb](betrieb.md) · [Projektstand](projektstand.md) · [Schnittstellen](schnittstellen.md)

Das Ziel ist `cloud-lab / grp-eg-aa`. Das eigene Backend liest OctoMesh direkt. Der frühere Dienst `tagessummen` war eine Übungsanwendung und ist aus dem Namespace entfernt.

Der eigene FH-Dienst ist intern ausgerollt. Backend, Importer und PostgreSQL laufen gemeinsam mit einer separaten Rollen-Demo. Am 07.12.2026 waren 734 vollständige Liefertage in FH-PostgreSQL verfügbar. Backend, Rollen-Demo und Importer nutzen das private Image `fh-liefertage-e343014fab`. Der [FH-Test der Liefertagsanzeige](liefertage.md#nachweis-im-dezember) ist dokumentiert. Die offenen Partner- und Security-Nachweise stehen im [M3-Testprotokoll](m3-testprotokoll.md).

## Dashboard für die Vorführung öffnen

Mit FH-VPN in WSL den Port-Forward zur Rollen-Demo öffnen und das Terminal offen lassen.

```bash
kubectl --kubeconfig ~/.kube/cloud-lab --context cloud-lab \
  -n grp-eg-aa port-forward deployment/eg-aa-dashboard-demo 18082:8080
```

Die [FH-Rollen-Demo](http://127.0.0.1:18082/dashboard) mit **Admin** und dem Liefertag **24.10.2026** öffnen. Das Demo-Deployment verwendet das gleiche Image mit `DASHBOARD_DEV_MODE=1` und lauscht nur auf Loopback im Pod. Es wird separat von `deploy/fh` gepflegt und hat keinen Service oder Ingress. Das reguläre Backend ist über `port-forward svc/eg-aa-backend 18081:80` mit derselben Kubeconfig und demselben Namespace erreichbar. Dort werden geschützte Daten erst nach einer gültigen Benutzeranmeldung ausgegeben.

## Manifeste

| Datei | Aufgabe |
| --- | --- |
| [kustomization.yaml](../deploy/fh/kustomization.yaml) | Setzt den Zielnamespace, erzeugt die nicht geheime Konfiguration und legt das Image für Backend und Importer zentral fest |
| [backend.yaml](../deploy/fh/backend.yaml) | FastAPI und Dashboard auf Container-Port 8080, interner Service auf Port 80, Start-, Liveness- und Readiness-Prüfungen |
| [importer.yaml](../deploy/fh/importer.yaml) | Ein Importer mit dem bestehenden automatischen Nachimport. Bei Updates wird die alte Instanz vor der neuen beendet. |
| [postgres.yaml](../deploy/fh/postgres.yaml) | PostgreSQL 16 mit einem 2-GiB-PVC und dem internen Service `eg-aa-postgres` |
| [networkpolicy.yaml](../deploy/fh/networkpolicy.yaml) | Separate NetworkPolicy für INFRA. Sie erlaubt eingehend Port 5432 von Backend und Importer im Teamnamespace. |
| [ingress.yaml](../deploy/fh/ingress.yaml) | Separater öffentlicher Health-Check über `eg-aa-backend.machasing.com` mit der Klasse `nginx` |

`kubectl kustomize deploy/fh` rendert die internen Ressourcen, die das Team selbst verwalten darf. Die separate PostgreSQL-NetworkPolicy steht als Sicherheitsmaßnahme durch INFRA aus. Den öffentlichen Health-Check-Ingress verwalten wir separat. Die Ressourcengrenzen liegen mit 1,5 CPU, 1,5 GiB RAM und 2 GiB persistentem Speicher für den Einzelbetrieb unter dem geprüften Teamkontingent von 4 CPU, 8 GiB RAM und 20 GiB Speicher. [INFRA-Vorgaben](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/07-team-infrastruktur.md) · [Ingress-Beispiel](https://github.com/fhgerald/vsct-lab-studierende/blob/main/beispiele/tagessummen/cluster/ingress.yaml)

## Öffentlicher Health-Check

Am 09.12.2026 wurde `ingress/eg-aa-backend` in `cloud-lab / grp-eg-aa` angelegt. Abschnitt 5 des FH-Onboardings beschreibt den automatisch eingerichteten DNS-Eintrag und das Wildcard-Zertifikat. Der Service-Katalog erlaubt einen öffentlichen Health-Check ohne Anmeldung. Das Manifest veröffentlicht ausschließlich `GET /healthz` über einen exakten Pfad. Die Antwort enthält Betriebsmetadaten zu Status, Pod und App-Version.

### Zugriff über Port-Forward

```mermaid
flowchart LR
    B["Unser Browser"] --> K["Unser kubectl · lokale Ports 18081 / 18082"]
    K -->|"FH-VPN, authentifizierter Tunnel"| A["INFRA · Kubernetes-API"]
    A -->|"18081 · Zielwahl über unseren Service :80"| P["EG-AA · regulärer Backend-Pod :8080"]
    A -->|"18082 · direkt zum Demo-Pod"| D["EG-AA · Rollen-Demo auf Pod-Loopback :8080"]
```

Der Service wählt bei `kubectl port-forward svc/eg-aa-backend` den Backend-Pod. Der Tunnel endet direkt am Pod-Port.

### Zugriff über den FH-Ingress

```mermaid
flowchart LR
    B["Browser / curl im Internet"] -.->|"Host auflösen"| DNS["INFRA · öffentlicher DNS"]
    B -->|"HTTPS :443"| C["INFRA · NGINX Ingress Controller + Wildcard-TLS"]
    B -.->|"HTTP :80 → HTTPS 308"| C
    C -->|"EG-AA-Ingress · nur /healthz exakt"| S["EG-AA · ClusterIP-Service eg-aa-backend · Port http :80"]
    S -->|"Zielport http :8080"| P["EG-AA · regulärer Backend-Pod"]
    C -->|"andere Pfade über HTTPS"| X["404"]
```

Die Service-Referenz bestimmt den Backend-Pod und den Zielport. Das Demo-Deployment hat keinen öffentlichen Pfad.

### Nachweis und Selbsttest

**Abgleich mit dem FH-Cluster.** `kubectl diff` meldete für `deploy/fh/ingress.yaml` keine Abweichung. Das interne Kustomize-Set unterscheidet sich beim Backend nur durch die fünf vorbereiteten optionalen AIT-/IMC-Umgebungsvariablen. Ihre Verweise auf `eg-aa-partner` sind im laufenden Backend noch nicht ausgerollt. Beim damaligen Ingress-Abgleich verwendeten Backend, Rollen-Demo und Importer noch das Image `fh-teilnahme-b51bdf2112`. Der aktuelle Funktionsstand `a8ab667` läuft mit `fh-liefertage-e343014fab`. PostgreSQL läuft mit gebundenem 2-GiB-PVC. Die getrennt gepflegte Rollen-Demo läuft mit Entwicklungsmodus, das reguläre Backend mit `DASHBOARD_DEV_MODE=0`. Bei der Abschlussprüfung wurde nichts neu ausgerollt.

| Geprüft am 09.12.2026 | Ergebnis |
| --- | --- |
| Lokal | kind-Server-Dry-Run im Übungsnamespace akzeptiert. Für einen lokalen Routing-Test fehlt in `kind-vsct` der Ingress Controller. 162 Backend-Tests bestanden, ein PostgreSQL-Integrationstest wurde übersprungen. |
| FH-Cluster | Server-Dry-Run und Apply erfolgreich. NGINX hat den Ingress synchronisiert. Die Service-Referenz `http:80` führt zum bereiten Backend-Pod auf `8080`. |
| Öffentlicher DNS und TLS | Öffentliche Resolver liefern einen A-Eintrag. Der HTTPS-Abruf mit öffentlicher DNS-Auflösung validiert das Let's-Encrypt-Zertifikat für `*.machasing.com`. Der WSL-Systemresolver löste beim Test weder den öffentlichen Host noch `github.com` auf. Öffentliche DNS-Resolver über Windows lieferten den Ingress-Eintrag. |
| Browser-Test ohne FH-VPN | Das Team hat den öffentlichen Health-Check im eigenen Browser erfolgreich aufgerufen. Der separate curl-Test bestätigte den HTTPS-Status und die Weiterleitung. |
| Erlaubte Route | HTTPS `GET /healthz` antwortet mit HTTP 200 und dem Status `ok`. Der gemeldete Pod entspricht dem Service-Endpunkt. HTTP antwortet mit 308 und derselben URL über HTTPS. |
| Gesperrte Pfade | `/`, `/healthz/`, `/dashboard`, Demo-Rollenroute, Swagger, Readiness und getestete Fach-APIs antworten über HTTPS mit 404. `POST /healthz` antwortet mit 405. |
| Intern | Reguläres Dashboard, Rollen-Demo, `/healthz` und `/readyz` liefern per Port-Forward 200. Die Demo-Übersicht liefert Daten mit 200. Die Datenroute des regulären Dashboards liefert ohne Login 404 und der interne Tagessummenabruf ohne Schlüssel 401. |

Das Teamkonto hat in `grp-eg-aa` keine Leseberechtigung zum Auflisten von EndpointSlices. `kubectl describe ingress` kann deshalb trotz funktionierender Route eine Fehlermeldung zu EndpointSlices anzeigen. Der ältere lesbare `Endpoints`-Eintrag und der öffentliche Health-Check zeigten denselben Backend-Pod auf Port `8080`.

Solange das FH-VPN verbunden ist, den Ingress und das Backend in WSL prüfen. Wenn Linux-`kubectl` in WSL `network is unreachable` meldet, erreicht Windows den Cluster in derselben VPN-Sitzung über `kubectl.exe` mit der Windows-Adresse der WSL-Kubeconfig.

```bash
cd ~/projekte/eg-aa
fh() {
  kubectl.exe --kubeconfig "$(wslpath -w "$HOME/.kube/cloud-lab")" \
    --context cloud-lab -n grp-eg-aa "$@"
}
fh get ingress eg-aa-backend -o wide
fh get svc eg-aa-backend
fh auth can-i list endpointslices.discovery.k8s.io
fh get endpoints eg-aa-backend
fh get pods
fh port-forward svc/eg-aa-backend 18081:80
```

Für den internen Test das Terminal geöffnet lassen und im Browser [das reguläre Dashboard](http://127.0.0.1:18081/dashboard) öffnen. Für die [Rollen-Demo](http://127.0.0.1:18082/dashboard) den Port-Forward in einem weiteren Terminal mit `fh port-forward deployment/eg-aa-dashboard-demo 18082:8080` starten. Die Funktion `fh` muss dort ebenfalls definiert sein. Danach den Port-Forward mit `Strg+C` beenden und das VPN für den öffentlichen Browser- und curl-Test trennen.

```bash
host=eg-aa-backend.machasing.com
getent ahostsv4 "$host"
curl -i --max-time 10 "https://$host/healthz"
curl -i --max-time 10 "http://$host/healthz"
curl -i --max-time 10 "https://$host/dashboard"
curl -i --max-time 10 "https://$host/eg/tagessummen"
```

Erwartet werden eine öffentliche DNS-Adresse, HTTPS 200 mit `"status":"ok"`, HTTP 308 mit `Location: https://eg-aa-backend.machasing.com/healthz` und HTTPS 404 für Dashboard und Fach-API. Auch im Browser ist nur die [Health-Check-URL](https://eg-aa-backend.machasing.com/healthz) freigegeben. Falls WSL außerhalb des VPN weiterhin keinen Internetzugang hat, die öffentlichen Tests im Windows-Browser und mit `curl.exe` wiederholen.

### Ändern oder deaktivieren

Für Kubernetes-Befehle das FH-VPN wieder verbinden. Eine spätere Änderung an `deploy/fh/ingress.yaml` einzeln anwenden und die positiven und negativen HTTPS-Tests wiederholen. Die Ressource bleibt außerhalb der internen Kustomization.

```bash
fh apply --dry-run=server -f "$(wslpath -w "$PWD/deploy/fh/ingress.yaml")"
fh apply -f "$(wslpath -w "$PWD/deploy/fh/ingress.yaml")"
# Bei Bedarf den öffentlichen Zugang deaktivieren
fh delete ingress eg-aa-backend
```

Vor einer Veröffentlichung von Dashboard-Daten den persönlichen OctoMesh-OIDC-Login und die Rollenprüfung mit echten FH-Konten nachweisen. Für eine öffentliche Partnerroute gelten der vereinbarte Datenumfang und OctoMesh Client Credentials aus dem Service-Katalog. EG-AA implementiert und testet diese Zugriffe. INFRA stellt den Controller, DNS und TLS bereit und ist Anlaufstelle für die Client-Registrierungen und die PostgreSQL-NetworkPolicy.

## Jetzt in WSL prüfen

```bash
cd ~/projekte/eg-aa
kubectl kustomize deploy/fh
docker build -f backend/Dockerfile -t eg-aa:fh-vorbereitung --build-arg APP_VERSION=fh-vorbereitung .
PYTHONPATH=backend .venv/bin/python -m pytest backend/ -q
```

Diese Befehle rendern YAML, bauen ein lokales Docker-Image und führen die Backend-Tests aus. Der Manifest-Satz und der Ingress wurden zusätzlich per Server-Dry-Run im vorhandenen lokalen kind-Cluster geprüft. Der lokale Containertest umfasste PostgreSQL, `/healthz`, `/readyz` mit OctoMesh und den geschützten Tagessummenabruf. Bei deaktiviertem Entwicklungsmodus blieb die Dashboard-Datenroute ohne Anmeldung gesperrt. Der Importer schrieb den Testtag 23.10.2026 mit 36 vollständigen Tagesaggregaten in eine leere temporäre PostgreSQL-Datenbank.

## Messdaten und Importstand am 09.12.2026

Der FH-Importer war bereit und hatte keine Neustarts. In den Logs und in PostgreSQL sind die automatischen Läufe am 07. und 08.12. jeweils gegen 21:31 Uhr Wiener Zeit belegt. Beide Läufe haben den 06.12. erneut gelesen. Der letzte gespeicherte Liefertag war der 07.12. mit 54 von 54 vollständigen Reihen. Der Abruf erfolgte vor dem nächsten Importfenster am 09.12. um 21:30 Uhr.

| Liefertag | OctoMesh und gespeicherter Stand |
| --- | --- |
| 06.12.2026 | 41 von 44 Reihen vollständig. Bei drei neu teilnehmenden Zählpunkten fehlen je vier Viertelstunden im Rohregister `G.01`, ein Verbraucher und zwei Erzeuger. Der Teilnahmezeitraum beginnt um 00:00 Uhr Wiener Zeit. Die fehlenden Intervalle enden um 00:15, 00:30, 00:45 und 01:00 Uhr. OctoMesh und PostgreSQL zeigen übereinstimmend je 92 von 96 Werten. |
| 07.12.2026 | 54 von 54 Reihen vollständig. Der automatische Lauf am 08.12. hat den Tag in PostgreSQL gespeichert. |
| 08.12.2026 | Alle 23 Rohmessreihen `G.01` vollständig. 31 Verteilungsreihen haben 0 von 96 Werten, darunter 15 × `G.03`, 8 × `G.01T` und 8 × `P.01T`. Davon entfallen 20 auf bereits am 05.12. teilnehmende Zählpunkte. Der Tag war vor dem Lauf am 09.12. noch nicht in PostgreSQL gespeichert. |
| 09.12.2026 | Der laufende Liefertag war noch nicht für die D+1-Verteilung und den automatischen Import fällig. |

Die FH-Kursanleitung nennt für die Verteilung des Vortags 20:00 UTC. Der EG-AA-Importer beginnt ab 20:30 UTC. Die 30-Tage-Ansicht bis 09.12. bestätigte 27 vollständige, einen unvollständigen und zwei noch nicht importierte Tage. Im gespeicherten Verlauf vom 02.12.2024 bis einschließlich 07.12.2026 waren alle 736 Kalendertage vorhanden. 735 waren vollständig. Der 06.12. war die einzige unvollständige Tagesbilanz. [FH-Kurs · Daten und Simulation](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/04-daten-und-simulation.md)

Kunden ohne Teilnahme am Liefertag werden bei der Bilanz nicht als fehlend gezählt. Für einen teilnehmenden Zählpunkt bleiben fehlende Intervalle offen. Der EG-Gesamtsaldo bleibt unvollständig, weil eine Summe der vorhandenen Werte die EG nur teilweise abbilden würde. Separat ausgewiesene Rohmengen wären am 08.12. möglich, die Verteilung und die berechnete EG-Tagesbilanz brauchen die fehlenden Register. Der lokale Nachmeldetest bestätigte mit isoliertem PostgreSQL, dass ein erneuter Import eine Lücke nach Eingang der Werte schließt. Alle 163 Backend-Tests bestanden. [Läufe prüfen und einen älteren Liefertag erneut importieren](betrieb.md#fh-import-prüfen)

## Erster FH-Prüfstand vom 05.12.2026

- Der Zugang zu `cloud-lab / grp-eg-aa` über FH-VPN und die persönliche kubeconfig funktioniert.
- Das lokale Image `eg-aa:fh-a5d65fd` (`linux/amd64`) wurde direkt aus dem Git-Stand `a5d65fd` gebaut. Health, OctoMesh-Zugang, Dashboard, API-Zugriffsschutz und der lesende PostgreSQL-Zugriff waren erfolgreich. Der Importer-Einstiegspunkt wurde geprüft. Alle 160 Backend-Tests einschließlich PostgreSQL-Nachmeldetest und der Server-Dry-Run im lokalen kind-Cluster waren erfolgreich.
- Ein Server-Dry-Run im FH-Namespace hat dem 2-GiB-PVC mit `ReadWriteOnce` automatisch `local-path` zugewiesen. Die Standardklasse muss im Manifest nicht angegeben werden. Der Dry-Run hat keinen PVC gespeichert. Beim Rollout prüfen, ob der PVC den Status `Bound` erreicht.

<a id="vor-dem-ersten-internen-rollout"></a>

## Nachweise und offene Punkte

1. **GHCR geprüft.** Backend und Importer verwenden das in der Kustomization fixierte private Image. Das Registry-Secret `eg-aa-ghcr` wurde beim Ausrollen erfolgreich verwendet.
2. **PostgreSQL-Netzwerkregel.** INFRA um die NetworkPolicy `eg-aa-postgres` aus `deploy/fh/networkpolicy.yaml` bitten. Das Teamkonto darf NetworkPolicies nur lesen. Die Wirksamkeit nach der Einrichtung für Backend und Importer nachweisen. Die temporäre Rollen-Demo bei diesem Test berücksichtigen.
3. **Zugangsdaten geprüft.** Die drei App-Secrets sind in `grp-eg-aa` angelegt. Der OctoMesh-Teamclient hat erfolgreich ein Token erhalten. Die Werte kommen aus geschützter Konfiguration und gehören weder in die Manifeste noch in die Registry. Der vorbereitete Build-Kontext enthält keine `.env`.

   | Secret im FH-Cluster | Schlüssel |
   | --- | --- |
   | `eg-aa-octomesh` | `OCTO_CLIENT_ID`, `OCTO_CLIENT_SECRET`. Der OctoMesh-Mandant `eg-aa` steht in der ConfigMap. |
   | `eg-aa-postgres` | `EG_POSTGRES_PASSWORT` als separates Passwort für die FH-Datenbank |
   | `eg-aa-api` | `API_KEY` für die technische EG-API. `EG_AIT_TAGESSUMMEN_KEY` kommt erst für den abgestimmten historischen AIT-Abruf hinzu. |

4. **Interner Smoke-Test.** PostgreSQL-Pod und gebundener Speicher wurden geprüft. Nach künftigen Rollouts zusätzlich Backend, Importer-Logs und Service-Erreichbarkeit prüfen. Einen Port-Forward zum eigenen `svc/eg-aa-backend` verwenden und `/healthz`, `/readyz` sowie die technische Tagesbilanz für einen bekannten Liefertag prüfen. `/readyz` bestätigt den OctoMesh-Zugang. Den Datenbankpfad zusätzlich über den Importstatus oder die geschützte AIT-Datenroute testen.
5. **Historie.** Der anfänglich leere FH-Speicher enthält die nachgeladene Historie. Bei Bedarf den Archivimport im FH-Importer für den gewünschten Zeitraum ausführen, zum Beispiel `python backend/import_tagessummen.py 2024-12-02 --bis 2026-12-01 --historie`, sobald Speicher und OctoMesh-Zugang verfügbar sind. Der Import überspringt bereits vollständige Tage. Nach dem Import die Abdeckung und den jüngsten gespeicherten Liefertag prüfen. Der automatische Import ergänzt laufend neu abgeschlossene Tage. Der am 07.12. geprüfte Bestand reicht vom 02.12.2024 bis 05.12.2026.
6. **Externer Zugriff.** Der [öffentliche Health-Check](#öffentlicher-health-check) ist aktiv und per HTTPS geprüft. Die Dashboard-HTML-Seite ist erreichbar. Die geschützten Datenschnittstellen benötigen für den regulären Browserbetrieb die vorgesehene OIDC-Anbindung. Die Manifeste setzen `DASHBOARD_DEV_MODE=0` und `EG_PARTNER_TEST=0`. Die [Partnerkonfiguration](schnittstellen.md#partnerzugänge-im-fh-cluster-vorbereiten) ist im Manifest vorbereitet und per Server-Dry-Run geprüft. Für die öffentliche Freigabe von AIT- oder IMC-Routen stehen die bestätigten Dienstzugänge und Partnerprüfungen aus. Der IMC-Versand außerhalb des lokalen Testmodus ist im Backend noch nicht freigeschaltet. Dash0 erfasst die Dienste unter `eg-aa-backend`, `eg-aa-dashboard-demo` und `eg-aa-importer`, wenn Telemetrie ins Gruppendataset gelangt. Instrumentierung und Pod-Log sind geprüft. Für die Bestätigung in Dash0 fehlt dem geprüften Konto Lesezugriff auf `grp-eg-aa`. [Dash0-Testanfrage](m3-testprotokoll.md#dash0-nachweis-vorbereiten--07122026) [Zugänge und Partnerverträge](schnittstellen.md)

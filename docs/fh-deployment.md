# FH-Bereitstellung und Betrieb

[Start](../README.md) · [Betrieb](betrieb.md) · [Projektstand](projektstand.md) · [Schnittstellen](schnittstellen.md)

Das Ziel ist `cloud-lab / grp-eg-aa`. Das eigene Backend liest OctoMesh direkt. Der frühere Dienst `tagessummen` war eine Übungsanwendung und ist aus dem Namespace entfernt.

Im FH-Namespace laufen das reguläre Backend, der automatische Importer und PostgreSQL. Das Backend nutzt das Portal-Image `fh-oidc-20261211`, der Importer bleibt auf `fh-liefertage-e343014fab`. Der [FH-Test der Liefertagsanzeige](liefertage.md#nachweis-im-dezember) und die offenen Partner- und Security-Nachweise im [M3-Testprotokoll](m3-testprotokoll.md) bleiben dokumentiert.

## Reguläres FH-Dashboard intern öffnen

Mit FH-VPN in Ubuntu (WSL) den Port-Forward zum regulären Backend öffnen und das Terminal offen lassen. Verwende dafür das Linux-`kubectl`. Bei der Prüfung konnte `kubectl.exe` den Windows-Port 18081 nicht binden. Mit dem Linux-`kubectl` war der Tunnel auf Port 18081 auch im Windows-Browser erreichbar.

```bash
kubectl --kubeconfig "$HOME/.kube/cloud-lab" --context cloud-lab -n grp-eg-aa \
  port-forward --address 127.0.0.1 svc/eg-aa-backend 18081:80
```

Die [Dashboard-Oberfläche](http://127.0.0.1:18081/dashboard) im Browser öffnen. Der Port-Forward dient der internen Prüfung. Die persönliche Anmeldung und der registrierte HTTPS-Rücksprung laufen auf dem Portal-Host.

## Persönlich am FH-Portal anmelden

Auf dem [EG-AA-Portal](https://eg-aa-portal.machasing.com/dashboard) **Anmelden** wählen und sich bei OctoMesh mit dem eigenen Konto im Mandanten `eg-aa` anmelden. Die registrierte Redirect-URI lautet `https://eg-aa-portal.machasing.com/callback/`; der Schrägstrich am Ende gehört dazu. Nach der Abmeldung führt OctoMesh zu `https://eg-aa-portal.machasing.com/` zurück.

Die öffentlichen OIDC-Einstellungen liegen in `backend.yaml`. `OIDC_SECRET` kommt ausschließlich aus dem Kubernetes-Secret `eg-aa-portal-oidc` im Namespace `grp-eg-aa`. Der separate Portal-Ingress veröffentlicht die Oberfläche, die Anmelderouten und die für zugeordnete Messreihen benötigte Benutzerroute. Die Fachrouten prüfen die Sitzung und die Rolle weiterhin im Backend. Der bestehende Health-Check hat einen eigenen Ingress. [FH-Client-Anleitung](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/13-eigener-oidc-client.md)

Der Callback wird aus dem Ingress-Zugriffslog und aus der automatischen HTTP-Instrumentierung für FastAPI und Starlette ausgenommen. Im Anwendungs-Zugriffslog steht nur der Callback-Pfad. Neu gestartete Backend-Pods verlangen eine erneute Anmeldung, weil die Sitzungen im Arbeitsspeicher der einzelnen Backend-Instanz liegen.

## Manifeste

| Datei | Aufgabe |
| --- | --- |
| [kustomization.yaml](../deploy/fh/kustomization.yaml) | Setzt den Zielnamespace, erzeugt die gemeinsame öffentliche Konfiguration und fixiert Backend- und Importer-Image getrennt |
| [backend.yaml](../deploy/fh/backend.yaml) | FastAPI und Dashboard auf Container-Port 8080, interner Service auf Port 80, Start-, Liveness- und Readiness-Prüfungen |
| [importer.yaml](../deploy/fh/importer.yaml) | Ein Importer mit dem bestehenden automatischen Nachimport. Bei Updates wird die alte Instanz vor der neuen beendet. |
| [postgres.yaml](../deploy/fh/postgres.yaml) | PostgreSQL 16 mit einem 2-GiB-PVC und dem internen Service `eg-aa-postgres` |
| [networkpolicy.yaml](../deploy/fh/networkpolicy.yaml) | Separate NetworkPolicy für INFRA. Sie erlaubt eingehend Port 5432 von Backend und Importer im Teamnamespace. |
| [ingress.yaml](../deploy/fh/ingress.yaml) | Separater öffentlicher Health-Check über `eg-aa-backend.machasing.com` mit der Klasse `nginx` |
| [portal-ingress.yaml](../deploy/fh/portal-ingress.yaml) | Separater HTTPS-Ingress für die Portal-Anmeldung und die damit geschützten Dashboard-Daten |

`kubectl kustomize deploy/fh` rendert die internen Ressourcen, die das Team selbst verwalten darf. Die separate PostgreSQL-NetworkPolicy steht als Sicherheitsmaßnahme durch INFRA aus. Den öffentlichen Health-Check-Ingress verwalten wir separat. Die Ressourcengrenzen liegen mit 1,5 CPU, 1,5 GiB RAM und 2 GiB persistentem Speicher für den Einzelbetrieb unter dem geprüften Teamkontingent von 4 CPU, 8 GiB RAM und 20 GiB Speicher. [INFRA-Vorgaben](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/07-team-infrastruktur.md) · [Ingress-Beispiel](https://github.com/fhgerald/vsct-lab-studierende/blob/main/beispiele/tagessummen/cluster/ingress.yaml)

## Öffentlicher Health-Check

Am 09.12.2026 wurde `ingress/eg-aa-backend` in `cloud-lab / grp-eg-aa` angelegt. Abschnitt 5 des FH-Onboardings beschreibt den automatisch eingerichteten DNS-Eintrag und das Wildcard-Zertifikat. Der Service-Katalog erlaubt einen öffentlichen Health-Check ohne Anmeldung. Das Manifest veröffentlicht ausschließlich `GET /healthz` über einen exakten Pfad. Die Antwort enthält Betriebsmetadaten zu Status, Pod und App-Version.

### Zugriff über Port-Forward

```mermaid
flowchart LR
    B["Unser Browser"] --> K["Unser kubectl · lokaler Port 18081"]
    K -->|"FH-VPN, authentifizierter Tunnel"| A["INFRA · Kubernetes-API"]
    A -->|"18081 · Zielwahl über unseren Service :80"| P["EG-AA · regulärer Backend-Pod :8080"]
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

Die Service-Referenz bestimmt den Backend-Pod und den Zielport.

### Nachweis und Selbsttest

**Historischer Abgleich am 09.12.2026.** `kubectl diff` meldete für `deploy/fh/ingress.yaml` keine Abweichung. Im internen Kustomize-Set waren fünf optionale AIT-/IMC-Umgebungsvariablen mit Verweisen auf `eg-aa-partner` vorbereitet. Sie waren im laufenden Backend noch nicht ausgerollt. Der damalige Funktionsstand `a8ab667` lief mit `fh-liefertage-e343014fab` und gebundenem 2-GiB-PVC. Die damalige separate Rollen-Demo verwendete den Entwicklungsmodus.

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

Solange das FH-VPN verbunden ist, den Ingress und das Backend in WSL prüfen. Falls Linux-`kubectl` in WSL `network is unreachable` meldet, lassen sich die Cluster-Ressourcen alternativ mit `kubectl.exe --kubeconfig "$(wslpath -w "$HOME/.kube/cloud-lab")" --context cloud-lab -n grp-eg-aa` prüfen.

```bash
cd ~/projekte/eg-aa
fh() {
  kubectl --kubeconfig "$HOME/.kube/cloud-lab" \
    --context cloud-lab -n grp-eg-aa "$@"
}
fh get ingress eg-aa-backend -o wide
fh get svc eg-aa-backend
fh auth can-i list endpointslices.discovery.k8s.io
fh get endpoints eg-aa-backend
fh get pods
fh port-forward --address 127.0.0.1 svc/eg-aa-backend 18081:80
```

Für den internen Test den Port-Forward geöffnet lassen und im Browser [das reguläre Dashboard](http://127.0.0.1:18081/dashboard) öffnen. Für einen unabhängigen öffentlichen Test den Health-Check ohne FH-VPN aufrufen.

```bash
host=eg-aa-backend.machasing.com
getent ahostsv4 "$host"
curl -i --max-time 10 "https://$host/healthz"
curl -i --max-time 10 "http://$host/healthz"
curl -i --max-time 10 "https://$host/dashboard"
curl -i --max-time 10 "https://$host/eg/tagessummen"
```

Erwartet werden eine öffentliche DNS-Adresse, HTTPS 200 mit `"status":"ok"`, HTTP 308 mit `Location: https://eg-aa-backend.machasing.com/healthz` und HTTPS 404 für das Dashboard am Backend-Host. Falls WSL außerhalb des VPN weiterhin keinen Internetzugang hat, die öffentlichen Tests im Windows-Browser und mit `curl.exe` wiederholen.

Seit 11.12.2026 veröffentlicht der [separat anzuwendende AIT-Ingress](../deploy/fh/ait-ingress.yaml) zusätzlich genau `GET /ait/v1/tagessummen` am Backend-Host. Ohne Token liefert der Pfad HTTP 401. Der bestätigte Dienstclient liefert HTTP 200 für einen gültigen Datumsbereich. Die [AIT-Übergabe](ait-tagessummen.md) enthält den vollständigen HTTPS-Test und die Token-Parameter.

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
2. **PostgreSQL-Netzwerkregel.** INFRA um die NetworkPolicy `eg-aa-postgres` aus `deploy/fh/networkpolicy.yaml` bitten. Das Teamkonto darf NetworkPolicies nur lesen. Die Wirksamkeit nach der Einrichtung für Backend und Importer nachweisen.
3. **Zugangsdaten geprüft.** Die drei App-Secrets sind in `grp-eg-aa` angelegt. Der OctoMesh-Teamclient hat erfolgreich ein Token erhalten. Die Werte kommen aus geschützter Konfiguration und gehören weder in die Manifeste noch in die Registry. Der vorbereitete Build-Kontext enthält keine `.env`.

   | Secret im FH-Cluster | Schlüssel |
   | --- | --- |
   | `eg-aa-octomesh` | `OCTO_CLIENT_ID`, `OCTO_CLIENT_SECRET`. Der OctoMesh-Mandant `eg-aa` steht in der ConfigMap. |
   | `eg-aa-postgres` | `EG_POSTGRES_PASSWORT` als separates Passwort für die FH-Datenbank |
   | `eg-aa-api` | `API_KEY` für die technische EG-API. Der historische AIT-Abruf verwendet ein getrenntes OctoMesh-Diensttoken. |

4. **Interner Smoke-Test.** PostgreSQL-Pod und gebundener Speicher wurden geprüft. Nach künftigen Rollouts zusätzlich Backend, Importer-Logs und Service-Erreichbarkeit prüfen. Einen Port-Forward zum eigenen `svc/eg-aa-backend` verwenden und `/healthz`, `/readyz` sowie die technische Tagesbilanz für einen bekannten Liefertag prüfen. `/readyz` bestätigt den OctoMesh-Zugang. Den Datenbankpfad zusätzlich über den Importstatus oder die geschützte AIT-Datenroute testen.
5. **Historie.** Der anfänglich leere FH-Speicher enthält die nachgeladene Historie. Bei Bedarf den Archivimport im FH-Importer für den gewünschten Zeitraum ausführen, zum Beispiel `python backend/import_tagessummen.py 2024-12-02 --bis 2026-12-01 --historie`, sobald Speicher und OctoMesh-Zugang verfügbar sind. Der Import überspringt bereits vollständige Tage. Nach dem Import die Abdeckung und den jüngsten gespeicherten Liefertag prüfen. Der automatische Import ergänzt laufend neu abgeschlossene Tage. Der am 07.12. geprüfte Bestand reicht vom 02.12.2024 bis 05.12.2026.
6. **Externer Zugriff.** Der [öffentliche Health-Check](#öffentlicher-health-check) und der [Anmeldestart am FH-Portal](#persönlich-am-fh-portal-anmelden) sind per HTTPS geprüft. Die Fachdaten benötigen eine berechtigte Portal-Sitzung. Die Manifeste setzen `DASHBOARD_DEV_MODE=0` und `EG_PARTNER_TEST=0`. Die vorbereitete [Partnerkonfiguration](schnittstellen.md#partnerzugänge-im-fh-cluster-vorbereiten) und der gemeinsame Partnerlauf bleiben separate Aufgaben. Dash0 erfasst die Dienste unter `eg-aa-backend` und `eg-aa-importer`, wenn Telemetrie ins Gruppendataset gelangt. Für die Bestätigung in Dash0 fehlt dem geprüften Konto Lesezugriff auf `grp-eg-aa`. [Dash0-Testanfrage](m3-testprotokoll.md#dash0-nachweis-vorbereiten--07122026)

## Vorführung und Rückbau am 11.12.2026

Für die Vorführung am 10.–11.12. war die separate FH-Rollen-Demo unter `eg-aa-demo.machasing.com` mit einem befristeten HTTPS-Zugang erreichbar. Der Test bestätigte HTTP 401 ohne Zugang, HTTP 200 für das Dashboard und die Admin-Bilanz vom 24.10., HTTP 200 für die zugeordneten Messreihen als Mitglied und HTTP 403 für dessen Zugriff auf die Gesamtübersicht. [Interner Rollen-Nachweis](m3-testprotokoll.md#rollen--und-dienstprüfung-in-fh--07122026) · [Historische Manifeste und Rückbauanleitung](https://github.com/akhlas2/eg-aa/tree/b37acd9c233d4b66f8fe08b2bc9b41189aafb767/deploy/fh/demo-vorfuehrung)

Nach der Vorführung wurden zuerst der Demo-Ingress, danach das separate Deployment `eg-aa-dashboard-demo` mit Proxy, Pods und ReplicaSets sowie Vorführ-Service, ConfigMap und Secret entfernt. Die verschlüsselte Vorführdatei wurde vom Windows-PC gelöscht. Die ältere ConfigMap `eg-aa-config-5c54cmtd74` blieb erhalten, weil ältere Rollout-Revisionen von Backend und Importer sie referenzieren. Die temporären Manifeste wurden aus dem aktiven Repository-Stand entfernt. `kubectl kustomize deploy/fh` enthält das reguläre Backend, den Importer, PostgreSQL, die Services für Backend und PostgreSQL sowie die gemeinsame Konfiguration.

Beim Vorher-nachher-Vergleich blieben der gebundene 2-GiB-PVC sowie Inhalt und Prüfsummen von 26.630 Tagessummen-Zeilen für 738 Liefertage und 5.184 gespeicherten Viertelstunden-Zeilen gleich.

Der interne Port-Forward lieferte HTTP 200 für `/dashboard` und `/readyz`. Die geschützte Dashboard-API und die Demo-Rollenroute antworteten ohne Zugang mit HTTP 404. Extern lieferte der reguläre Health-Check HTTP 200, die Dashboard-Pfade lieferten HTTP 404.

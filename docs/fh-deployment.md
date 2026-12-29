# FH-Bereitstellung und Betrieb

[Start](../README.md) · [Lokaler Betrieb](betrieb.md) · [Projektstand](projektstand.md) · [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix)

## Portalschutz vom 27.12.2026

`fh-portal-schutz-20261227` ergänzt Antwortheader, Sitzungsbereinigung und HTTPS-Prüfungen im Backend. Health und Readiness liefern im Erfolgsfall nur noch den Status. Pod und Image sind über Kubernetes ersichtlich. Die öffentliche Adressierung bleibt gleich. Importer und PostgreSQL behalten ihre Images. [Prüfprotokoll](asvs-level-1.md#prüfprotokoll-vom-27122026)

## Backend-Release vom 27.12.2026

`fh-passwort-20261227` ergänzt Sperrliste und [Passwortfrist](betrieb.md#persönliches-kundenpasswort). Nur das Backend-Image wechselt. Der lokale Testlauf mit beiden PostgreSQL-Optionen umfasst 245 bestandene Tests. Der [Kontentest](../backend/test_kundenverwaltung.py) simuliert Ablauf und Reset in einer temporären Tabelle für beide Hostvarianten. Die nachstehende Pod-Tabelle dokumentiert den früheren Stand.

## Architektur im FH-Cluster

Bestandsaufnahme vom 13.12.2026 im Kontext `cloud-lab`. Die FH stellt DNS, nginx und TLS bereit. Jede Ingress-Regel zeigt auf denselben internen HTTP-Service. Rollouts können die Pod-Namen ändern.

```mermaid
flowchart TB
    Browser["Browser"] -->|HTTPS| Portal
    AIT["AIT"] -->|HTTPS mit Bearer| History
    Check["Monitoring"] -->|HTTPS| Health
    subgraph NS["Namespace grp-eg-aa"]
        Portal["Ingress eg-aa-portal"] --> S
        History["Ingress eg-aa-ait-tagessummen"] --> S
        Health["Ingress eg-aa-backend"] --> S
        S["Service eg-aa-backend · 80"] --> B["Deployment eg-aa-backend · 1 Pod · 8080"]
        B --> DB["Service eg-aa-postgres · Headless · 5432"]
        I["Deployment eg-aa-importer · 1 Pod"] --> DB
        DB --> PG["StatefulSet eg-aa-postgres · 1 Pod"]
        PG --> PVC[("daten-eg-aa-postgres-0 · 2 Gi")]
    end
    B --> O["OctoMesh Identity und GraphQL"]
    I --> O
```

| Workload und Strategie | Pod bei der Prüfung | Image mit Digest im Manifest |
|---|---|---|
| Deployment `eg-aa-backend` · RollingUpdate | `eg-aa-backend-6d5f5db879-n7g4z` | `ghcr.io/akhlas2/eg-aa:fh-logout-20261213` |
| Deployment `eg-aa-importer` · Recreate | `eg-aa-importer-969cc97fb-jc27w` | `ghcr.io/akhlas2/eg-aa:fh-liefertage-e343014fab` |
| StatefulSet `eg-aa-postgres` | `eg-aa-postgres-0` | `postgres:16` |

Alle drei Pods liefen mit 1/1 Ready und null Neustarts. Der PVC war `Bound` (local-path, RWO). Das Kontingent zeigte 3/30 Pods, 1,5/4 CPU und 1.536 MiB/8 GiB an Limits, 2/20 GiB Speicher und 0/1 LoadBalancer. Der Importer läuft als Schleife ohne Readiness-Probe. Für die Funktionsprüfung zählt der letzte erfolgreiche Import.

| Host | Ingress | Weitergeleitete Pfade |
|---|---|---|
| `eg-aa-portal.machasing.com` | [eg-aa-portal](../deploy/fh/portal-ingress.yaml) | Exakt `/`, `/callback/`, `/eg/benutzer/datenqualitaet` sowie Präfixe `/dashboard` und `/auth` |
| `eg-aa-backend.machasing.com` | [eg-aa-backend](../deploy/fh/ingress.yaml) | Exakt `/healthz` |
| `eg-aa-backend.machasing.com` | [eg-aa-ait-tagessummen](../deploy/fh/ait-ingress.yaml) | Exakt `/ait/v1/tagessummen`, [Diensttoken erforderlich](ait-tagessummen.md) |

## Persönlich am FH-Portal anmelden

Im [FH-Dashboard](https://eg-aa-portal.machasing.com/dashboard) **Mit OctoMesh anmelden** wählen und beim FH-Identitätsdienst im Mandanten `eg-aa` anmelden. Der Client `eg-aa-portal` verwendet exakt `https://eg-aa-portal.machasing.com/callback/` und nach dem Logout `https://eg-aa-portal.machasing.com/`. Bei einem Pod-Wechsel erneut anmelden. Die [OIDC-Sequenz und Rollengrenzen](sicherheit.md) erklären, welche Daten verfügbar sind.

**Abmelden** beendet die Portalsitzung. Bei OctoMesh-Anmeldung steht `acr_values=tenant:eg-aa` in der URL von `/connect/endsession`, damit OctoMesh den Client vor der Prüfung des Rücksprungs findet (ID2052). Client-ID, ID-Token und die registrierte Startadresse mit abschließendem `/` bleiben im POST-Formular. Auf der OctoMesh-Seite **Abgemeldet** auf **Zurück zur Anwendung** klicken. Über `/` öffnet sich wieder die Anmeldeseite unter `/dashboard`.

## Kundenkonto in FH testen

1. Im [Portal](https://eg-aa-portal.machasing.com/dashboard) **Mit OctoMesh anmelden** und als Admin **Kundenverwaltung** öffnen.
2. Bestehenden Kunden suchen, z. B. `1002`. **Konto anlegen** bestätigen und das einmal angezeigte Zufallspasswort sicher übernehmen. Bei bestehendem Konto das aktuelle Passwort verwenden.
3. Im privaten Browserfenster dasselbe Portal öffnen. Unter **Als Kunde anmelden** Kundennummer und FH-Kundenpasswort eingeben. Am 10.12.2026 **Tag**, **Monat** und **Jahr** vergleichen. [Ansichten](dashboard.md) · [Passwort und Sperre](betrieb.md#kundenverwaltung-im-dashboard)

`EG_KUNDENLOGIN=fh` aktiviert den Zugang ausschließlich für das HTTPS-Portal mit FH-PostgreSQL. Das Anlegen betrifft nur den Portalzugang. OctoMesh-Stammdaten bleiben erhalten. Lokale Passwörter werden nicht übernommen.

**Rollout 13.12.2026** · Nur das Backend aktualisiert. 237 Tests bestanden. Beide Anmeldewege im Browser sichtbar. Ohne Sitzung antworteten Konten- und Daten-API mit 403. Im Pod waren 21 Kunden und zunächst keine FH-Konten vorhanden. Für 1001 und 1002 waren die Zählpunkte getrennt und die Tages-, Monats- und Jahreswerte stimmig. Prüfsummen von 26.738 Tagessummen- und 5.184 Viertelstundenzeilen blieben gleich. Der persönliche FH-Test nach Schritt 1–3 steht aus.

## Nachweis und Selbsttest

Kubernetes erfordert FH-VPN oder eduroam und die persönliche kubeconfig. Im WSL-Checkout die Funktion im jeweiligen Terminal definieren. Linux-`kubectl` bevorzugen. Falls nur Windows den Cluster erreicht, im Funktionskörper die erste Zeile durch `kubectl.exe --kubeconfig "$(wslpath -w "$HOME/.kube/cloud-lab")"` mit abschließendem Zeilenfortsetzungszeichen ersetzen.

```bash
cd ~/projekte/eg-aa
fh() {
  kubectl --kubeconfig "$HOME/.kube/cloud-lab" \
    --context cloud-lab -n grp-eg-aa "$@"
}
fh get deploy,sts,pods,svc,ingress,pvc,networkpolicy
fh get quota
fh exec eg-aa-postgres-0 -- psql -U eg_aa -d eg_aa -c \
  "SELECT automatisch_bis, letzter_erfolg FROM importstatus WHERE mandant='eg-aa'"
fh exec eg-aa-postgres-0 -- psql -U eg_aa -d eg_aa -c \
  "SELECT liefertag, sum(fehlend), sum(ausgeschlossen) FROM tagessummen WHERE mandant='eg-aa' GROUP BY liefertag HAVING sum(fehlend)>0 OR sum(ausgeschlossen)>0 ORDER BY liefertag"
```

[Messdaten und HTTPS-Ergebnisse vom 12.12.](m3-testprotokoll.md#prüfung-am-12122026) · [Importzeit und Nachlieferungen](betrieb.md#fh-import-prüfen)

## Reguläres FH-Dashboard intern öffnen

```bash
fh port-forward --address 127.0.0.1 svc/eg-aa-backend 18081:80
```

Das Terminal offen lassen. Im zweiten Terminal `curl -i http://127.0.0.1:18081/readyz` für Konfiguration und OctoMesh-Tokenabruf verwenden. Die [interne Oberfläche](http://127.0.0.1:18081/dashboard) liefert das HTML. Für die persönliche Sitzung führt der Anmeldelink zum registrierten Portal-Host. Bei belegtem Port einen vorhandenen Tunnel prüfen oder im zugehörigen Terminal mit Strg+C beenden. Lokales Backend und FH-Tunnel haben getrennte Ports.

## Öffentlicher Health-Check

```bash
base=https://eg-aa-backend.machasing.com
curl -i "$base/healthz"
curl -i "$base/ait/v1/tagessummen"
curl -i "$base/readyz"
curl -i https://eg-aa-portal.machasing.com/dashboard -o /dev/null -w '%{http_code}\n'
```

Erwartet werden der Reihe nach 200, 401 ohne AIT-Token, 404 und 200. Health meldet Prozessstatus, Pod und Version. Die Portalantwort belegt die HTML-Auslieferung. Für fachliche Prüfungen mit dem passenden Konto anmelden.

## Manifeste und Rollout

Die [Kustomization](../deploy/fh/kustomization.yaml) rendert [Backend](../deploy/fh/backend.yaml), [Importer](../deploy/fh/importer.yaml), [PostgreSQL](../deploy/fh/postgres.yaml), beide Services und die gemeinsame ConfigMap. Die drei Ingress-Dateien werden einzeln verwaltet. Die [NetworkPolicy](../deploy/fh/networkpolicy.yaml) ist ein Vorschlag für INFRA. Aktuell gibt es im Namespace keine NetworkPolicy.

- Das aktive `eg-aa-config-hth95fch4g` entspricht dem gerenderten Namen. Backend und Importer nutzen diese ConfigMap. Die ältere Revision bleibt für Rollbacks erhalten.
- Vor einem Rollout müssen die Referenzen stimmen. `eg-aa-ghcr` dient dem Image-Pull, `eg-aa-octomesh` liefert `OCTO_CLIENT_ID` und `OCTO_CLIENT_SECRET`, `eg-aa-postgres` liefert `EG_POSTGRES_PASSWORT`, `eg-aa-api` liefert `API_KEY` und `eg-aa-portal-oidc` liefert `OIDC_SECRET`. Secret-Werte bleiben außerhalb von Git und Protokollen.
- Der Rollout entfernte die alte optionale Referenz auf `EG_AIT_TAGESSUMMEN_KEY`. Die öffentliche AIT-Route prüft weiterhin Diensttokens. Beide Testmodi bleiben aus.
- Die optionalen Partnerreferenzen sind im Deployment vorhanden. Die ConfigMap `eg-aa-partner` fehlt, damit fehlen die Ziele. Es gibt keine konfigurierte Mitgliederdatei. Dash0 ergänzt Instrumentierung zur Laufzeit. [Sichtbarkeit im Dataset am 27.12. bestätigt](m3-testprotokoll.md#dash0).

Für den Vergleich vor einer Freigabe den Manifeststand rendern und serverseitig validieren. Am 12.12. akzeptierte der Server alle folgenden Ressourcen. Die drei Ingress-Regeln, Services und ConfigMap meldeten `unchanged`, die drei Workloads `configured`. Bei den Hauptcontainern stimmten Images, Ressourcen, Probes, Startargumente und die im Soll enthaltenen Umgebungsvariablen überein. Vor einem echten Apply den vollständigen Diff prüfen. Die folgenden Prüfungen speichern keine Ressourcen.

```bash
kubectl kustomize deploy/fh
fh apply --dry-run=server -k deploy/fh
fh apply --dry-run=server -f deploy/fh/ingress.yaml -f deploy/fh/portal-ingress.yaml -f deploy/fh/ait-ingress.yaml
```

Bei einem **freigegebenen Release** aus dem geprüften Commit das Image gemäß [Build-Anleitung](betrieb.md#eigenes-image-lokal) für `linux/amd64` bauen, mit eindeutigem Tag in `ghcr.io/akhlas2/eg-aa` veröffentlichen und Tag plus Digest des betroffenen Images aktualisieren. `eg-aa-portal-backend` bezeichnet das Backend, `eg-aa-backend` in der Image-Liste den Importer. Das manuelle Verfahren ist belegt. Der Nachweis der gemeinsamen CI/CD-Vorlage fehlt.

Vor einer Änderung Diff und Auswirkungen auf alle Workloads prüfen. Für einen freigegebenen vollständigen Abgleich `fh apply -k deploy/fh` verwenden. Einzelne Ingress-Änderungen erst nach internem Test mit `fh apply -f deploy/fh/ait-ingress.yaml` bzw. der konkret geänderten Datei anwenden. Mit `fh rollout status deployment/eg-aa-backend` und den obigen Prüfungen kontrollieren. Bei einer fehlerhaften Backend-Version vorherigen Digest im Manifest wiederherstellen und abgleichen. `fh rollout undo deployment/eg-aa-backend` setzt im Fehlerfall eine vorhandene Deployment-Revision zurück. Ingress und Datenbank getrennt prüfen. PVC und Daten sind kein Bestandteil eines Image-Rollbacks.

## Historische Nachweise

Am 05.12. wurden die ersten lokalen Container und die Speicherklasse per Dry-Run geprüft. Am 09.12. waren von 736 gespeicherten Tagen 735 vollständig. Der [damalige Betriebsbericht](https://github.com/akhlas2/eg-aa/blob/ce94e09/docs/fh-deployment.md) und die [Lückenanalyse](liefertage.md#nachweis-im-dezember) erhalten die Details.

## Vorführung und Rückbau am 11.12.2026

Für die Vorführung am 10.–11.12. war die separate FH-Rollen-Demo unter `eg-aa-demo.machasing.com` mit einem befristeten HTTPS-Zugang erreichbar. Der Test bestätigte HTTP 401 ohne Zugang, HTTP 200 für das Dashboard und die Admin-Bilanz vom 24.10., HTTP 200 für die zugeordneten Messreihen als Mitglied und HTTP 403 für dessen Zugriff auf die Gesamtübersicht. [Interner Rollen-Nachweis](m3-testprotokoll.md#rollen--und-dienstprüfung-in-fh--07122026) · [Historische Manifeste und Rückbauanleitung](https://github.com/akhlas2/eg-aa/tree/b37acd9c233d4b66f8fe08b2bc9b41189aafb767/deploy/fh/demo-vorfuehrung)

Nach der Vorführung wurden zuerst der Demo-Ingress, danach das separate Deployment `eg-aa-dashboard-demo` mit Proxy, Pods und ReplicaSets sowie Vorführ-Service, ConfigMap und Secret entfernt. Die verschlüsselte Vorführdatei wurde vom Windows-PC gelöscht. Die ältere ConfigMap `eg-aa-config-5c54cmtd74` blieb erhalten, weil ältere Rollout-Revisionen von Backend und Importer sie referenzieren. Die temporären Manifeste wurden aus dem aktiven Repository-Stand entfernt. `kubectl kustomize deploy/fh` enthält das reguläre Backend, den Importer, PostgreSQL, die Services für Backend und PostgreSQL sowie die gemeinsame Konfiguration.

Beim damaligen Vorher-nachher-Vergleich blieben der gebundene 2-GiB-PVC sowie Inhalt und Prüfsummen von 26.630 Tagessummen-Zeilen für 738 Liefertage und 5.184 gespeicherten Viertelstunden-Zeilen gleich.

Der interne Port-Forward lieferte HTTP 200 für `/dashboard` und `/readyz`. Die geschützte Dashboard-API und die Demo-Rollenroute antworteten ohne Zugang mit HTTP 404. Extern lieferte der reguläre Health-Check HTTP 200, die Dashboard-Pfade am Backend-Host lieferten HTTP 404.


## Referenzhandel im FH-Portal

Nur für EG-AA-Administratoren über die persönliche Portalsitzung. Der technische Host
hat keinen Referenzzugriff. Der Schalter EG_REFERENZHANDEL=fh aktiviert den Secret-Mount
eg-aa-referenz (Schlüssel config im dotenv-Format mit EG_REF_ID, EG_REF_KEY und
EG_REF_TESTPOSITION). Keine Secret-Werte in Git. Das Backend speichert Aufträge, Zuteilungen und Buchungen in der bestehenden
PostgreSQL-Datenbank eg_aa. Vor der ersten Inbetriebnahme scripts/handelsjournal.sql
mit psql -v ON_ERROR_STOP=1 -1 in dieser Datenbank ausführen. Die Tabellen werden
auch bei vollständigen pg_dump-Sicherungen erfasst. Das bisherige SQLite-Volume
eg-aa-referenz-journal bleibt bis zur Freigabe schreibgeschützt eingebunden.
Bei einem Rollback zuerst neue PostgreSQL-Aufträge abgleichen, da SQLite seit
der Umstellung nicht mehr aktualisiert wird. Lokale und FH-Journale sind getrennt. Beide lesen
die Positionen derselben EG auf der Referenzplattform. Nach unklarer Übermittlung
zuerst aktualisieren und nur in derselben Umgebung wiederholen.

Im Portal unter Referenzhandel einen Liefertag wählen. Nur bei offenem Markt vor
Annahmeschluss und nach Bestätigung wird geschrieben. Storno belegt den Tag endgültig.
Der 20.11.2026 bleibt geschützt. Die Grundabrechnung bietet eine separate Vorschau
für geprüfte Abschlüsse anderer Tage. Die Partnersimulation bleibt lokal.

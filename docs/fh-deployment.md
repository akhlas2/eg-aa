# FH-Bereitstellung vorbereiten

[Start](../README.md) · [Betrieb](betrieb.md) · [Projektstand](projektstand.md) · [Schnittstellen](schnittstellen.md)

Das Ziel ist `cloud-lab / grp-eg-aa`. Das eigene Backend liest OctoMesh direkt. Der frühere Dienst `tagessummen` war eine Übungsanwendung und ist aus dem Namespace entfernt.

Der eigene FH-Betrieb steht aus. Die lokalen Ergebnisse für Abrechnung, Partnerdienste und Zugriffskontrolle sowie die offenen Nachweise für den gemeinsamen FH-Lauf stehen im [M3-Testprotokoll](m3-testprotokoll.md).

## Manifeste

| Datei | Aufgabe |
| --- | --- |
| [kustomization.yaml](../deploy/fh/kustomization.yaml) | Setzt den Zielnamespace, erzeugt die nicht geheime Konfiguration und legt das Image für Backend und Importer zentral fest |
| [backend.yaml](../deploy/fh/backend.yaml) | FastAPI und Dashboard auf Container-Port 8080, interner Service auf Port 80, Start-, Liveness- und Readiness-Prüfungen |
| [importer.yaml](../deploy/fh/importer.yaml) | Ein Importer mit dem bestehenden automatischen Nachimport. Bei Updates wird die alte Instanz vor der neuen beendet. |
| [postgres.yaml](../deploy/fh/postgres.yaml) | PostgreSQL 16 mit einem 2-GiB-PVC und dem internen Service `eg-aa-postgres` |
| [networkpolicy.yaml](../deploy/fh/networkpolicy.yaml) | Separate NetworkPolicy für INFRA. Sie erlaubt eingehend Port 5432 von Backend und Importer im Teamnamespace. |
| [ingress.yaml](../deploy/fh/ingress.yaml) | Separater Entwurf für den Zugang über den vorgeschlagenen Host `eg-aa-backend.machasing.com` mit der im Labor verwendeten Klasse `nginx` |

`kubectl kustomize deploy/fh` rendert die internen Ressourcen, die das Team selbst verwalten darf. INFRA legt die separate NetworkPolicy vor dem App-Start an. Der Ingress kommt erst bei der Freigabe des externen Zugangs hinzu. Die Ressourcengrenzen liegen mit 1,5 CPU, 1,5 GiB RAM und 2 GiB persistentem Speicher für den Einzelbetrieb unter dem geprüften Teamkontingent von 4 CPU, 8 GiB RAM und 20 GiB Speicher. [INFRA-Vorgaben](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/07-team-infrastruktur.md) · [Ingress-Beispiel](https://github.com/fhgerald/vsct-lab-studierende/blob/main/beispiele/tagessummen/cluster/ingress.yaml)

## Jetzt in WSL prüfen

```bash
cd ~/projekte/eg-aa
kubectl kustomize deploy/fh
docker build -f backend/Dockerfile -t eg-aa:fh-vorbereitung --build-arg APP_VERSION=fh-vorbereitung .
PYTHONPATH=backend .venv/bin/python -m pytest backend/ -q
```

Diese Befehle rendern YAML, bauen ein lokales Docker-Image und führen die Backend-Tests aus. Der Manifest-Satz und der Ingress wurden zusätzlich per Server-Dry-Run im vorhandenen lokalen kind-Cluster geprüft. Der lokale Containertest umfasste PostgreSQL, `/healthz`, `/readyz` mit OctoMesh und den geschützten Tagessummenabruf. Bei deaktiviertem Entwicklungsmodus blieb die Dashboard-Datenroute ohne Anmeldung gesperrt. Der Importer schrieb den Testtag 23.10.2026 mit 36 vollständigen Tagesaggregaten in eine leere temporäre PostgreSQL-Datenbank.

## FH-Prüfstand vom 05.12.2026

- Der Zugang zu `cloud-lab / grp-eg-aa` über FH-VPN und die persönliche kubeconfig funktioniert.
- Das lokale Image `eg-aa:fh-a5d65fd` (`linux/amd64`) wurde direkt aus dem Git-Stand `a5d65fd` gebaut. Health, OctoMesh-Zugang, Dashboard, API-Zugriffsschutz und der lesende PostgreSQL-Zugriff waren erfolgreich. Der Importer-Einstiegspunkt wurde geprüft. Alle 160 Backend-Tests einschließlich PostgreSQL-Nachmeldetest und der Server-Dry-Run im lokalen kind-Cluster waren erfolgreich.
- Ein Server-Dry-Run im FH-Namespace hat dem 2-GiB-PVC mit `ReadWriteOnce` automatisch `local-path` zugewiesen. Die Standardklasse muss im Manifest nicht angegeben werden. Der Dry-Run hat keinen PVC gespeichert. Beim Rollout prüfen, ob der PVC den Status `Bound` erreicht.

## Vor dem ersten internen Rollout

1. **GHCR geprüft.** Backend und Importer verwenden das private Image `ghcr.io/akhlas2/eg-aa:fh-a5d65fd`, fixiert auf dessen Digest. Ein temporärer Pod in `grp-eg-aa` hat dieses Image mit dem vorhandenen Registry-Secret `eg-aa-ghcr` heruntergeladen und den Testbefehl ausgeführt. Der Test-Pod wurde anschließend entfernt.
2. **PostgreSQL-Netzwerkregel.** INFRA um die NetworkPolicy `eg-aa-postgres` aus `deploy/fh/networkpolicy.yaml` bitten. Das Teamkonto darf NetworkPolicies nur lesen. Die Regel vor dem Start der Datenbank durch INFRA einrichten lassen und beim ersten Start ihre Wirksamkeit prüfen.
3. **Zugangsdaten.** Drei eigene Secrets im Zielnamespace bereitstellen. Die Werte kommen aus geschützter Konfiguration und gehören weder in die Manifeste noch in die Registry. Der vorbereitete Build-Kontext enthält keine `.env`.

   Das FH-Datenbankpasswort und der technische API-Schlüssel sind in den lokalen, Git-ignorierten Dateien `.env.fh.postgres` und `.env.fh.api` vorbereitet. Im FH-Namespace wurden die App-Secrets noch nicht angelegt. Für `eg-aa-octomesh` den gültigen, gegebenenfalls ausgetauschten Dienstzugang verwenden.

   | Secret im FH-Cluster | Schlüssel |
   | --- | --- |
   | `eg-aa-octomesh` | `OCTO_CLIENT_ID`, `OCTO_CLIENT_SECRET`. Der OctoMesh-Mandant `eg-aa` steht in der ConfigMap. |
   | `eg-aa-postgres` | `EG_POSTGRES_PASSWORT` als separates Passwort für die FH-Datenbank |
   | `eg-aa-api` | `API_KEY` für die technische EG-API. `EG_AIT_TAGESSUMMEN_KEY` kommt erst für den abgestimmten historischen AIT-Abruf hinzu. |

4. **Interner Smoke-Test nach der Freigabe.** Zuerst auf den PostgreSQL-Pod und den gebundenen Speicher warten. Danach Backend, Importer-Logs und Service-Erreichbarkeit prüfen. Einen Port-Forward zum eigenen `svc/eg-aa-backend` verwenden und `/healthz`, `/readyz` sowie die technische Tagesbilanz für einen bekannten Liefertag prüfen. `/readyz` bestätigt den OctoMesh-Zugang. Den Datenbankpfad zusätzlich über den Importstatus oder die geschützte AIT-Datenroute testen.
5. **Historie.** Der neue FH-Speicher startet leer. Den vorhandenen Archivimport im FH-Importer für den gewünschten Zeitraum ausführen, zum Beispiel `python backend/import_tagessummen.py 2024-12-02 --bis 2026-12-01 --historie`, sobald Speicher und OctoMesh-Zugang verfügbar sind. Der Import überspringt bereits vollständige Tage. Nach dem Import die Abdeckung und den jüngsten gespeicherten Liefertag prüfen. Der automatische Import ergänzt laufend neu abgeschlossene Tage.
6. **Externer Zugriff.** Hostname, Wildcard-Zertifikat und Browser-Anmeldung mit INFRA bestätigen, bevor der Ingress freigegeben wird. Die Dashboard-HTML-Seite und die geschützten Datenschnittstellen benötigen für einen nutzbaren Browserbetrieb die echte OIDC-Anbindung. Die Manifeste setzen `DASHBOARD_DEV_MODE=0` und `EG_PARTNER_TEST=0`. AIT-Dienstzugang und IMC-Testmarkt sind nach dem internen Betrieb separat abzustimmen. Der IMC-Versand außerhalb des lokalen Testmodus ist im Backend noch nicht freigeschaltet. Dash0 für den Team-Namespace mit INFRA prüfen. [Zugänge und Partnerverträge](schnittstellen.md)

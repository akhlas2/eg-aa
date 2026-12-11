# EG-AA-Tagessummen für das AIT-Prognoseteam

**Stand 11.12.2026: lokal geprüft, noch keine FH-Freigabe.** Die vorgesehene Adresse ist `https://eg-aa-backend.machasing.com/ait/v1/tagessummen`. Der bestehende öffentliche Ingress beantwortet dort derzeit HTTP 404. [OpenAPI-Entwurf](ait-tagessummen.openapi.json)

## Fachlicher Umfang und Vertrag

Die FH-Aufgabe sieht Tagessummen je Energiegemeinschaft für das Prognoseteam vor. Diese API liefert je Wiener Liefertag nur die fünf vollständigen, plausiblen EG-Registeraggregate und die daraus berechneten Kennzahlen. Sie enthält weder Kunden- und Zählpunktkennungen noch einzelne Messwerte. Die AIT-OpenAPI v1.0, intern datiert auf den 27.11. und am 28.11. vorgelegt, beschreibt die andere Richtung: EG-AA beauftragt AIT über `POST /v1/forecasts` und holt das Ergebnis per `GET` ab. Der gemeinsame Vertrag für **AIT → EG-AA** ist noch abzustimmen. Diese Beschreibung ist der EG-AA-Vorschlag für genau diesen Datenabruf. Ein Tagesprofil ist nicht Teil dieses Endpunkts. [Aufgaben Team EG](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md) · [Aufgaben Team Prognose](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/09-team-prognose.md)

| Parameter | Pflicht | Bedeutung |
|---|---|---|
| `von` | Ja | Erster angefragter Wiener Kalendertag, inklusive, `YYYY-MM-DD`. |
| `bis` | Ja | Letzter angefragter Wiener Kalendertag, inklusive. Muss vor heute und spätestens bei D−2 liegen. Maximal 731 Tage je Anfrage. |
| `liefertag` | Ja | Zieltag D der Prognose, auch historisch. Die Grenze `bis ≤ D−2` ist verbindlich. |

Die Daten stammen aus PostgreSQL. Pro Register müssen alle erwarteten Intervalle in Qualität L1 oder L2 und ihre Mengen vorhanden sein. Tage mit fehlenden, ausgeschlossenen oder widersprüchlichen Werten werden vollständig ausgelassen. Als Verteilungsabgleich gilt `|G.03 − (G.01T − P.01T)| ≤ 0,001 kWh`. Die Zeitumstellung kann tagsweise 23 oder 25 Stunden ergeben. `omittedDayCount` zählt alle ausgelassenen Tage. `incompleteDates` weist Tage mit vorhandenen, aber nicht nutzbaren Daten aus. Tage ohne gespeicherte Zeilen erhöhen nur `omittedDayCount`. `dataUntil` ist der letzte tatsächlich gelieferte Tag oder `null`.

Die positive Position entspricht einem Angebot, die negative einem Bedarf. Die Nettoformel lautet `netKwh = P.01T − (Verbrauch − G.03)`. Die Antwort enthält daneben den gemessenen Verbrauch, die gemessene Erzeugung und das Angebot nach G.01T. Erzeugung und Angebot sind unterschiedliche Register.

## OctoMesh-Zugang

| Parameter | Wert |
|---|---|
| Token-Endpunkt | `https://connect.machasing.com/connect/token` |
| `grant_type` | `client_credentials` |
| `client_id` | `eg-aa-ait` |
| `client_secret` | `<CLIENT_SECRET>` aus der freigegebenen Secret-Ablage |
| `acr_values` | `tenant:eg-aa` |
| `resource` | Falls OctoMesh die eigene API-URI als Empfänger bereitstellt, deren bestätigten Wert mitsenden. |
| `scope` | Nur mitsenden, falls für diese API ein eigener Scope tatsächlich bereitgestellt und dem Client zugewiesen wurde. |
| Erwartete Audience im Token | Der von OctoMesh für diese API bestätigte Empfänger, lokal als `EG_AIT_AUDIENCE` konfiguriert. |

### Geprüfte Empfängerbindung

OctoMesh stellt für `eg-aa-ait` signierte RS256-Access-Tokens mit `typ=at+jwt`, `tenant_id=eg-aa` und `client_id=eg-aa-ait` aus. `client_id` benennt den anfragenden Dienst. `aud` benennt die Fach-API, bei der das Token eingelöst werden darf. In der geprüften Konfiguration enthält das Token kein `aud`, obwohl die Portaloberfläche eine `Client URI` anzeigt. Die Ressourcen-API muss bei JWT-Access-Tokens ihre eigene Audience prüfen. [RFC 9068, Abschnitt 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4) · [FH-Zugangsregeln](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/02-zugang.md)

| Versuch mit dem vorhandenen Client | Ergebnis |
|---|---|
| Client Credentials ohne Scope, mit allen vier Studio-Scopes oder mit Teilmengen | HTTP 200. Die verifizierten Tokens enthalten kein `aud`. |
| Resource Indicator mit der Tagessummen-URL | HTTP 400 `invalid_target`, mit und ohne Scope. |
| Token Exchange zur eigenen Tagessummen-URL | HTTP 400 `invalid_target`. |
| Token-Introspektion mit `client_secret_basic` und `client_secret_post` | HTTP 401 `invalid_client` bei beiden Varianten. |
| Client Credentials mit DPoP-Proof | HTTP 200 und weiterhin ein gewöhnliches Bearer-Token ohne `cnf` oder `aud`. Zertifikatgebundene Access-Tokens werden laut Discovery nicht angeboten. |
| Lokaler Abruf mit echten OctoMesh-Tokens, ohne Scope sowie mit allen vier Studio-Scopes | HTTP 401. Die fehlende Audience sperrt den Abruf vor dem Datenbankzugriff. |

Der Resource Indicator nach [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) kann eine Audience ohne selbst definierten AIT-Scope ermöglichen, sofern der Identity-Service den Empfänger kennt. DPoP und zertifikatgebundene Tokens betreffen zusätzlich die Senderbindung. Die getestete Konfiguration liefert keine dieser Bindungen für diesen Dienstzugriff. [OAuth Security BCP, Abschnitt 4.10](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.10)

1. Mit der FH-Betreuung/INFRA klären, ob eine bereits registrierte, ausschließlich dieser API zugeordnete Audience genutzt werden kann. Der Backend-Wert `EG_AIT_AUDIENCE` übernimmt den bestätigten Empfänger exakt, etwa die Tagessummen-URL oder einen bestehenden Ressourcennamen. Falls keine passende Audience existiert, muss der Identity-Dienst die Ressource kennen. Die zuvor vorgeschlagenen Namen `eg-aa-ait-tagessummen` und `eg-aa-ait-tagessummen.read` sind optional. [OctoMesh-API-Ressource](https://docs.meshmakers.cloud/docs/apiReference/Communication.Contracts/datatransferobjects/apiresourcedto)
2. Es wurde keine reine Studio-Einstellung am bestehenden Client gefunden, die ohne bekannte Ressource eine Audience für diese API ausstellt. Falls OctoMesh für die Ressource einen Scope verlangt, in **Access → Clients → eg-aa-ait → Allowed Scopes** den bestätigten dedizierten Scope zuweisen und ihn im Backend als `EG_AIT_SCOPE` konfigurieren. Bleibt `EG_AIT_SCOPE` leer, akzeptiert das Backend ausschließlich ein Token ohne Scope, weiterhin mit der korrekten Audience. Die Berechtigung zum AIT-Abruf wird in der Fach-API exklusiv an die Dienstidentität `eg-aa-ait` im Mandanten `eg-aa` gebunden. Rollen und Gruppen in Studio bleiben leer. Allgemeine Scopes wie `octo_api` und `octo_api.read_only` bleiben unzugeordnet. [OctoMesh-Client-Konfiguration](https://docs.meshmakers.cloud/docs/userGuide/studio/access/clients) · [FH-Client-Anleitung](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/13-eigener-oidc-client.md)
3. Ein echtes Token lokal prüfen und einen erfolgreichen Abruf (HTTP 200) sowie Ablehnungen ohne, mit ungültigem und mit einem fremden Token belegen. Danach nur das reguläre Backend auf das neue Image aktualisieren, intern prüfen und die [separate Ingress-Vorlage](../deploy/fh/ait-ingress.vorlage.yaml) anwenden. Sie veröffentlicht ausschließlich den exakten AIT-Pfad am bestehenden Backend-Host. Portal, Importer, PostgreSQL und Health-Check bleiben beim jeweiligen bestehenden Deployment und Ingress. Das AIT-Client-Secret braucht der Ressourcenserver zur JWT-Prüfung nicht.

## Abrufbeispiel nach Freigabe

In einem interaktiven Ubuntu-Terminal ausführen. Die Passworteingabe bleibt verdeckt und das Token im Arbeitsspeicher. Den Secret-Wert ausschließlich über den dafür freigegebenen Kanal beziehen.

```bash
python3 - <<'PY'
import getpass
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

class KeineWeiterleitung(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

http = build_opener(KeineWeiterleitung())

parameter = {
    "grant_type": "client_credentials",
    "client_id": "eg-aa-ait",
    "client_secret": getpass.getpass("AIT-Client-Secret: "),
    "acr_values": "tenant:eg-aa",
}
if scope := os.environ.get("EG_AIT_SCOPE"):
    parameter["scope"] = scope
if resource := os.environ.get("EG_AIT_RESOURCE_INDICATOR"):
    parameter["resource"] = resource
form = urlencode(parameter).encode()
token_request = Request(
    "https://connect.machasing.com/connect/token", data=form,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
)
query = urlencode({"von": "2026-10-24", "bis": "2026-10-24", "liefertag": "2026-10-26"})
try:
    with http.open(token_request, timeout=15) as response:
        token = json.load(response)["access_token"]
except HTTPError as error:
    raise SystemExit(f"Token-Endpunkt antwortet mit HTTP {error.code}") from None
request = Request(
    "https://eg-aa-backend.machasing.com/ait/v1/tagessummen?" + query,
    headers={"Authorization": "Bearer " + token},
)
try:
    with http.open(request, timeout=15) as response:
        print(json.dumps(json.load(response), indent=2))
except HTTPError as error:
    raise SystemExit(f"Tagessummen-API antwortet mit HTTP {error.code}") from None
PY
```

Beispiel mit geprüften EG-AA-Tageswerten. Der HTTP-200-Abruf gegen das lokale PostgreSQL wurde mit einem isoliert signierten Testtoken bestätigt.

```json
{
  "communityId": "eg-aa",
  "timeZone": "Europe/Vienna",
  "fromDate": "2026-10-24",
  "throughDate": "2026-10-24",
  "dataUntil": "2026-10-24",
  "omittedDayCount": 0,
  "incompleteDates": [],
  "days": [{
    "date": "2026-10-24",
    "hours": 24,
    "consumptionKwh": 1438.391,
    "productionKwh": 962.201,
    "selfCoverageKwh": 816.124,
    "offeredKwh": 962.126,
    "surplusKwh": 146.002,
    "shortfallKwh": 622.267,
    "netKwh": -476.265
  }]
}
```

| Status | Bedeutung |
|---|---|
| 200 | Aggregierte Antwort. Bei ausschließlich ausgelassenen Tagen ist `days` leer. |
| 401 | Diensttoken fehlt, die Signatur oder der Aussteller passt nicht, das Token ist abgelaufen oder die Audience fehlt bzw. stimmt nicht. |
| 403 | Geprüftes Token für die Audience, dessen Client, Mandant, Scope oder Benutzerbindung für AIT nicht berechtigt ist. |
| 404 | Der Pfad ist im Ingress noch nicht freigegeben. |
| 422 | Datum fehlt, Fenster ist ungültig oder größer als 731 Tage, oder Stichtag D−2 wurde verletzt. |
| 503 | PostgreSQL, der Identity-Schlüsseldienst oder die Konfiguration ist nicht verfügbar. |

Der Abruf hat nur Leserechte für die EG-AA-Tagessummen. Er erteilt keine Rechte auf OctoMesh-Datenrouten, Dashboard, Adminfunktionen oder andere Mandanten. Der lokale AIT-Simulator verwendet weiterhin seinen Testschlüssel im ausdrücklich lokalen Testmodus.

# EG-AA-Tagessummen für das AIT-Prognoseteam

**Stand 12.12.2026** · [GET /ait/v1/tagessummen](https://eg-aa-backend.machasing.com/ait/v1/tagessummen) · [OpenAPI 1.0.0](ait-tagessummen.openapi.json)

Team AA betreibt den Abruf in FH. EG-AA hat den HTTPS-Abruf mit echten Diensttokens geprüft. Die Bestätigung aus dem AIT-System und die gemeinsame Vertragsfreigabe stehen aus. [Prüfprotokoll](m3-testprotokoll.md#prüfung-am-12122026)

## Fachlicher Umfang und Vertrag

Die FH-Aufgabe sieht Tagessummen je Energiegemeinschaft für das Prognoseteam vor. Diese API liefert je Wiener Liefertag nur die fünf vollständigen, plausiblen EG-Registeraggregate und die daraus berechneten Kennzahlen. Sie enthält weder Kunden- und Zählpunktkennungen noch einzelne Messwerte. Die AIT-OpenAPI v1.0, intern datiert auf den 27.11. und am 28.11. vorgelegt, beschreibt die andere Richtung: EG-AA beauftragt AIT über `POST /v1/forecasts` und holt das Ergebnis per `GET` ab. Der gemeinsame Vertrag für **AIT → EG-AA** ist noch abzustimmen. Diese Beschreibung ist der EG-AA-Vorschlag für genau diesen Datenabruf. Ein Tagesprofil ist nicht Teil dieses Endpunkts. [Aufgaben Team EG](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md) · [Aufgaben Team Prognose](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/09-team-prognose.md)

| Parameter | Pflicht | Bedeutung |
|---|---|---|
| `von` | Ja | Erster angefragter Wiener Kalendertag, inklusive, `YYYY-MM-DD`. |
| `bis` | Ja | Letzter angefragter Wiener Kalendertag, inklusive. Muss vor heute und spätestens bei D−2 liegen. Maximal 731 Tage je Anfrage. |
| `liefertag` | Ja | Zieltag D der Prognose, auch historisch. Die Grenze `bis ≤ D−2` ist verbindlich. |

Die Daten stammen aus PostgreSQL. Pro Register müssen alle erwarteten Intervalle in Qualität L1 oder L2 und ihre Mengen vorhanden sein. Tage mit fehlenden, ausgeschlossenen oder widersprüchlichen Werten werden vollständig ausgelassen. Als Verteilungsabgleich gilt `|G.03 − (G.01T − P.01T)| ≤ 0,001 kWh`. Die Zeitumstellung kann tagsweise 23 oder 25 Stunden ergeben. `omittedDayCount` zählt alle ausgelassenen Tage. `incompleteDates` weist Tage mit vorhandenen, aber nicht nutzbaren Daten aus. Tage ohne gespeicherte Zeilen erhöhen nur `omittedDayCount`. `dataUntil` ist der letzte tatsächlich gelieferte Tag oder `null`.

Eine positive Nettomenge entspricht einem Angebot, eine negative einem Bedarf. Die Nettoformel lautet `netKwh = P.01T − (Verbrauch − G.03)`. Die Antwort enthält daneben den gemessenen Verbrauch, die gemessene Erzeugung und das Angebot nach G.01T. Erzeugung und Angebot sind unterschiedliche Register.

## OctoMesh-Zugang

| Parameter | Wert |
|---|---|
| Token-Endpunkt | `https://connect.machasing.com/connect/token` |
| `grant_type` | `client_credentials` |
| `client_id` | `eg-aa-ait` |
| `client_secret` | `<CLIENT_SECRET>` aus der freigegebenen Secret-Ablage |
| `acr_values` | `tenant:eg-aa` |
| `scope`, `resource` | Weglassen. |

### Serverseitige Autorisierung

Die Fach-API erlaubt den Abruf ausschließlich der signierten Dienstidentität `client_id=eg-aa-ait` im Mandanten `eg-aa`. Sie verlangt ein RS256-Access-Token mit `typ=at+jwt` vom Aussteller `https://connect.machasing.com/` und prüft Signatur und Zeitclaims `exp`, `nbf` und `iat` mit dessen öffentlichen Schlüsseln. Sie weist Tokens mit Audience, Benutzerkennung, Scope, Rollen oder Sendernachweis ab. Die Prüfung gilt ausschließlich für diesen Endpunkt. Das Backend braucht das AIT-Client-Secret zur Prüfung nicht. In Studio bleibt der Client bei `client_credentials` mit Secret und ohne Rollen oder Gruppen. [OctoMesh-Client-Konfiguration](https://docs.meshmakers.cloud/docs/userGuide/studio/access/clients) · [FH-Zugangsregeln](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/02-zugang.md)

OctoMesh stellt hier Bearer-Tokens ohne `aud` oder `cnf` aus. Diese haben keine kryptografische Empfänger- oder Senderbindung. Wer ein gültiges Token des AIT-Clients erlangt, kann es bis zum Ablauf für diese Route verwenden. Deshalb ist `eg-aa-ait` ausschließlich für diesen Abruf vorgesehen und sein Token wird nur an die dokumentierte HTTPS-Adresse gesendet. Dieses OctoMesh-Tokenprofil weicht bei der Audience vom JWT-Profil aus RFC 9068 ab. Die frühere Prüfung mit Resource Indicator und Token Exchange zur Tagessummen-URL ergab jeweils `invalid_target`. [RFC 9068, Abschnitt 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4) · [OAuth Security BCP, Abschnitt 4.10](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.10)

## Anfrageablauf

```mermaid
sequenceDiagram
    participant A as AIT-Prognosedienst
    participant O as OctoMesh Identity
    participant E as EG-AA über HTTPS
    participant D as PostgreSQL
    A->>O: POST /connect/token als Formular, vier Parameter laut Tabelle
    O-->>A: access_token und Gültigkeit
    A->>E: GET /ait/v1/tagessummen mit von, bis, liefertag und Bearer
    E->>O: Öffentliche Signaturschlüssel bei Bedarf abrufen
    E->>E: RS256, Issuer, Zeit, Mandant und Dienstidentität prüfen
    alt Token fehlt oder ungültig
        E-->>A: 401
    else Dienstidentität oder Profil unzulässig
        E-->>A: 403
    else Zeitraum ungültig oder nach D−2
        E-->>A: 422
    else Zulässige Anfrage
        E->>D: Register für eg-aa im inklusiven Zeitraum laden
        D-->>E: L1/L2-Mengen und Vollständigkeit
        E->>E: Plausibilität prüfen und EG-Summen bilden
        E-->>A: 200 JSON mit days und ausgelassenen Tagen
    end
```

`Authorization: Bearer <access_token>` gehört nur an die angegebene HTTPS-Route. Nach Ablauf erneut Client Credentials verwenden. Die URL exakt ohne abschließenden Schrägstrich verwenden. Bei langen Zeiträumen in Blöcke von höchstens 731 Kalendertagen teilen und `liefertag` beibehalten. Ausgelassene Tage bei Nachlieferung erneut abrufen. Eine leere Liste ist keine Nullproduktion.

## Abrufbeispiel

In einem interaktiven Ubuntu-Terminal ausführen. Die Passworteingabe bleibt verdeckt und das Token im Arbeitsspeicher. Den Secret-Wert ausschließlich über den dafür freigegebenen Kanal beziehen.

```bash
python3 - <<'PY'
import getpass
import json
import warnings
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

class KeineWeiterleitung(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

http = build_opener(KeineWeiterleitung())
warnings.simplefilter("error", getpass.GetPassWarning)

parameter = {
    "grant_type": "client_credentials",
    "client_id": "eg-aa-ait",
    "client_secret": getpass.getpass("AIT-Client-Secret: "),
    "acr_values": "tenant:eg-aa",
}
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

Beispiel mit geprüften EG-AA-Tageswerten. Der Abruf für den 24.10.2026 lieferte lokal, FH-intern und über öffentliches HTTPS mit einem echten OctoMesh-Token HTTP 200 und einen vollständigen Tag.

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
| 401 | Diensttoken fehlt, ist ungültig, abgelaufen, noch nicht gültig oder enthält eine Audience. |
| 403 | Signiertes Token mit anderer Client-ID, anderem Mandanten oder einem für diesen Abruf unzulässigen Claim. |
| 422 | Datum fehlt, Fenster ist ungültig oder größer als 731 Tage, oder Stichtag D−2 wurde verletzt. |
| 503 | PostgreSQL, der Identity-Schlüsseldienst oder die Konfiguration ist nicht verfügbar. |

Ein fehlendes oder ungültiges Token ergab über öffentliches HTTPS jeweils HTTP 401. Ein echtes Token von `eg-aa-api` sowie ein echtes AIT-Token mit den vier Studio-Scopes ergaben HTTP 403. Der Ingress veröffentlicht am Backend-Host ausschließlich den [exakten AIT-Pfad](../deploy/fh/ait-ingress.yaml) zusätzlich zu `/healthz`. Der lokale AIT-Simulator verwendet weiterhin seinen Testschlüssel im ausdrücklich lokalen Testmodus.

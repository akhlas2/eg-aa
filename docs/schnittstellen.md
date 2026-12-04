# Schnittstellen und Zugriffe

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Projektstand](projektstand.md)

## Inhaltsverzeichnis

- [EG-AA-API](#eg-aa-api)
- [Benutzer und Dienstzugriffe](#benutzer-und-dienstzugriffe)
- [AIT liest die EG-Historie](#ait-liest-die-eg-historie)
- [EG-AA fragt eine Prognose an](#eg-aa-fragt-eine-prognose-an)
- [Position am IMC-Testmarkt](#position-am-imc-testmarkt)

## EG-AA-API

Die [interaktive API-Dokumentation](http://127.0.0.1:8000/docs) zeigt Routen, Eingaben, Zugriff und Antworten. Mit **Try it out** und **Execute** kannst du eine echte Anfrage an die laufende App schicken. [OpenAPI als JSON](http://127.0.0.1:8000/openapi.json) enthält dieselbe Beschreibung in maschinenlesbarer Form für andere Teams und deren Testwerkzeuge. Datumsparameter verwenden ISO `JJJJ-MM-TT`.

| Route | Zweck und Datenquelle | Zugriff |
|---|---|---|
| `GET /healthz` | Prüft, ob der Prozess antwortet. | Ohne Dienstschlüssel |
| `GET /readyz` | Prüft die OctoMesh-Konfiguration und den Tokenabruf. | Ohne Dienstschlüssel |
| `GET /eg/tagessummen` | kWh und Anzahl der Viertelstundenwerte je Register aus OctoMesh. Entweder `datum` oder `von` und `bis` für bis zu 31 Tage eingeben. | `X-API-Key` |
| `GET /eg/tagesbilanz` | Liefert Überschuss, Bedarf, Nettoenergie und Verteilungsabgleich für einen Liefertag bei vollständigen Messreihen. | `X-API-Key` |
| `GET /eg/datenqualitaet` | Prüft die Viertelstunden einer einzelnen Messreihe über `anker_id`. | `X-API-Key` |
| `GET /eg/datenqualitaet/gesamt` | Prüft alle Messreihen für einen Liefertag. | `X-API-Key` |
| `GET /eg/benutzer/datenqualitaet/gesamt` | Gesamtprüfung für einen Liefertag | Bearer-Token mit Adminrolle |
| `GET /eg/benutzer/datenqualitaet` | Einzelner Messdaten-Anker für einen Liefertag | Bearer-Token und serverseitig geprüfte Zählpunktzuordnung |
| `GET /ait/v1/tagessummen` | Vollständige historische EG-Aggregate aus PostgreSQL | Eigener AIT-Bearer-Schlüssel |
| `POST /dashboard/api/prognose` | Startet eine Prognose für den Liefertag und liefert den Auftragsstatus. | Admin-Token oder lokaler Entwicklungsmodus, mit `X-EG-AA-Action: 1` |
| `GET /dashboard/api/prognose` | Ruft Status und gegebenenfalls Ergebnis desselben Auftrags ab. | Admin-Token oder lokaler Entwicklungsmodus |
| `POST /dashboard/api/testmarkt` | Sendet die aus der Prognose abgeleitete Position an den lokalen Testmarkt. | Admin-Token oder lokaler Entwicklungsmodus, mit `X-EG-AA-Action: 1` |

Der frühere Pfad `/tagessummen?von=…&bis=…` bleibt für bestehende Aufrufe erreichbar. In Swagger steht die zusammengeführte Funktion unter `/eg/tagessummen`.

Unter **Schemas** zeigt `AITHistorie` den Aufbau der Antwort für einen ganzen Zeitraum und `AITTag` die Daten eines einzelnen historischen Liefertags. `HTTPValidationError` und `ValidationError` beschreiben die Fehlermeldungen bei ungültigen Eingaben und das jeweils betroffene Feld.

`GET /dashboard` liefert die HTML-Oberfläche. Die Datenseiten unter `/dashboard/api/` sind geschützt. Ihre wichtigsten Datenpfade sind:

- `uebersicht` kombiniert die OctoMesh-Qualitätsprüfung, den Verteilungsabgleich und die direkte Ist-Bilanz für einen Tag.
- `datenqualitaet/zeitraum` nimmt `von` und `bis` inklusiv entgegen und antwortet direkt aus OctoMesh mit je einer JSON-Zeile pro geprüftem Tag (`application/x-ndjson`).
- `importstatus`, `importlaeufe`, `nettoverlauf` und `monatsprofil` lesen PostgreSQL. Die beiden Auswertungsrouten unterstützen `zeitraum=30|90|365|alle`.
- `GET /dashboard/api/tagesprofil` liest gespeicherte Viertelstunden. `POST /dashboard/api/tagesprofil` lädt sie für einen gewählten Tag mit vollständigen Tagessummen bei Bedarf nach. Der POST benötigt `X-EG-AA-Action: 1`.
- `grundabrechnung` liefert Tageswerte aus OctoMesh und weist Zählpunkte ohne Kundenzuordnung aus. Mit `kundennummer` wird der 30-Tage-Kundenverlauf geladen.
- `prognose` nimmt mit `POST` einen Auftrag an beziehungsweise liest mit `GET` den Status. `POST /dashboard/api/testmarkt` sendet eine Position an den lokalen Testmarkt. Beide POST-Aufrufe erfordern zusätzlich `X-EG-AA-Action: 1`.

## Benutzer und Dienstzugriffe

**Authorize** hinterlegt die Zugangsdaten für die nachfolgenden Swagger-Aufrufe. `EGAAApiKey` verwendet den lokalen `API_KEY` als Header `X-API-Key`. `EGAAUserToken` verwendet ein persönliches OIDC-Zugriffstoken und `AITTagessummen` den separaten `EG_AIT_TAGESSUMMEN_KEY`. Bei den beiden Bearer-Feldern nur den Tokenwert eingeben. Swagger ergänzt `Bearer` im HTTP-Header.

Die Gesamtansicht verlangt die Adminrolle für EG-AA. Für die Entwicklung ermöglicht `DASHBOARD_DEV_MODE=1` den direkten Loopback-Zugriff über `localhost` oder `127.0.0.1` ohne Authentifizierungsheader. Der lokale Rollenumschalter setzt ein Sitzungscookie für eine Demo-Identität. Das Mitglied darf damit über die Benutzer-API nur Messreihen des in `EG_DASHBOARD_DEMO_ZAEHLPUNKT` hinterlegten Zählpunkts prüfen. Im FH-Manifestsatz ist der Entwicklungsmodus deaktiviert. Für die spätere Browser-Anmeldung ist ein eigener, registrierter OIDC-Client vorgesehen. [Lokale Demo im Dashboard](dashboard.md#lokale-rollen-demo)

Das Backend prüft bereits RS256-Signatur, JWKS, Aussteller, Audience, Ablaufdatum, Client-ID und Mandant. Die Rolle aus dem validierten Token steuert den Zugriff. Bei Mitgliedern liefert eine serverseitige Zuordnungsdatei die erlaubten Zählpunkte für die Einzelprüfung. Die Tests verwenden signierte Testtokens und eine simulierte JWKS-Antwort. Die Browser-Anmeldung mit der echten FH-Konfiguration steht aus.

| Einstellungen | Bedeutung |
|---|---|
| `EG_OIDC_ISSUER`, `EG_OIDC_JWKS_URL` | HTTPS-Aussteller und Schlüssel-URL |
| `EG_OIDC_AUDIENCE`, `EG_OIDC_CLIENT_ID` | Erwartete API-Audience und Client-ID. Der Code verlangt unterschiedliche Werte. |
| `EG_OIDC_ADMIN_ROLLE`, `EG_OIDC_MITGLIED_ROLLE` | Erwartete Werte im Claim `role` |
| `EG_OIDC_MITGLIEDER_DATEI` | Geschützte lokale Zuordnung von Benutzer-ID zu Zählpunkt-`rtId` |

Der technische `X-API-Key`, der eingehende AIT-Schlüssel und die ausgehenden Partnerzugänge haben unterschiedliche Zwecke. Das Backend verwaltet die Schlüssel. Das Browser-JavaScript ruft nur die eigenen Dashboard-Routen auf. [Backend-Konfiguration](betrieb.md#konfiguration)

## AIT liest die EG-Historie

`GET /ait/v1/tagessummen?von=…&bis=…` nimmt den inklusiven historischen Zeitraum entgegen und prüft den separaten `EG_AIT_TAGESSUMMEN_KEY` als Bearer-Token. Die optionale Angabe `liefertag` begrenzt das Datenende auf **D−2**, also zwei Tage vor dem prognostizierten Liefertag. Der angefragte Zeitraum endet vor dem heutigen Wiener Liefertag.

Die Antwort enthält EG-Tagessummen in kWh, Zeitzone, tatsächlichen Datenstand und Angaben zu ausgelassenen Tagen. Sie enthält nur vollständige Tagesaggregate. Einzelne Zählpunkte und Kundenkennungen bleiben in der EG-Anwendung. Das Format und die Dienstberechtigung sind lokal geprüft. Für den gemeinsamen Abruf sind Hostname und Zugang mit AIT abzustimmen.

## EG-AA fragt eine Prognose an

Der bestätigte Vertrag **AIT v1.0** (`openapi-v1.0.yaml`) definiert `POST /v1/forecasts` mit `requestId`, `communityId` und `deliveryDay`. EG-AA verwendet eine stabile Auftrags-ID je Mandant und Liefertag. Die Anwendung ruft den Status über `GET /v1/forecasts/{requestId}` ab. Sie prüft die Identität des Auftrags und die D−2-Grenze im Ergebnis.

Der ausgehende Zugang verwendet `EG_AIT_URL` und `EG_AIT_API_KEY` als Bearer-Schlüssel. Der lokale Testdienst liest die EG-Historie und liefert ein reproduzierbares Testresultat. Im gemeinsamen Lauf betreibt AIT das eigentliche Prognosemodell.

## Position am IMC-Testmarkt

Für den bestätigten Vertrag **IMC v0.3.1** (`openapi_alex_v0.3.1.yaml`) bildet EG-AA die Tagesposition aus AITs prognostiziertem `netKwh`. Positiv ergibt `OFFER`, negativ `DEMAND`. Die absolute Menge wird auf drei Nachkommastellen in kWh gerundet. Bei null wird keine Position erzeugt.

Der lokale Ablauf prüft über `GET /markets/{deliveryDate}` Tagesauflösung, offenen Markt und Marktschluss. Er sendet die Position über `POST /positions` mit `EG_IMC_API_KEY` als `X-API-Key` und stabiler `Idempotency-Key`-UUID. Derselbe Versand liefert im Test dieselbe Positions-ID. Aufträge und Positionen des Testdienstes liegen im Arbeitsspeicher.

Der Versand ist im aktuellen Backend auf `EG_PARTNER_TEST=1` und den lokalen Testdienst begrenzt. Für den späteren FH-Partnerlauf werden der IMC-Endpunkt, Dienstberechtigung und die Verarbeitung der Zuteilungen benötigt. [Lokalen Vertragstest starten](betrieb.md#tests-und-fehlerdiagnose)

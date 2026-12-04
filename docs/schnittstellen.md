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

Die Dashboard-Antwort enthält bei fertiger Prognose auch `ist_vergleich`. Sie liest die vollständige Netto-Tagesbilanz des angefragten Liefertags aus PostgreSQL und liefert `ist_kwh`, die Richtung `ist_position`, die Differenz `differenz_kwh` (Ist minus Prognose) und `absolute_abweichung_kwh`. Bei fehlenden, unvollständigen oder momentan nicht abrufbaren Ist-Daten enthält der Vergleich nur den passenden Status. Die eigenständige Positionsableitung verwendet weiterhin den Prognosewert.

## Position am IMC-Testmarkt

Für den bestätigten Vertrag **IMC v0.3.1** (`openapi_alex_v0.3.1.yaml`) bildet EG-AA die Tagesposition aus AITs prognostiziertem `netKwh`. Positiv ergibt `OFFER`, negativ `DEMAND`. Die absolute Menge wird auf drei Nachkommastellen in kWh gerundet. Bei null wird keine Position erzeugt.

Der lokale Ablauf prüft über `GET /markets/{deliveryDate}` Tagesauflösung, offenen Markt und Marktschluss. Er sendet die Position über `POST /positions` mit `EG_IMC_API_KEY` als `X-API-Key` und stabiler `Idempotency-Key`-UUID. Derselbe Versand liefert im Test dieselbe Positions-ID. Aufträge und Positionen des Testdienstes liegen im Arbeitsspeicher.

Der Positionsversand verwendet `EG_PARTNER_TEST=1` und den lokalen Testdienst. Im lokalen Admin-Dashboard erzeugt `POST /dashboard/api/testmarkt/abschluss` mit `X-EG-AA-Action: 1` den simulierten Abschluss für die eigene Position. Wiederholte Aufrufe liefern denselben Abschluss. Für den späteren FH-Partnerlauf braucht der lesende IMC-Client die bestätigte HTTPS-Adresse, Dienstberechtigung und die eigene IMC-Gemeinschafts-ID in `EG_IMC_COMMUNITY_ID`. [Lokalen Vertragstest starten](betrieb.md#tests-und-fehlerdiagnose)

### Marktgeschäfte in der lokalen Abrechnung

Die lokale Admin-Ansicht liest die Tagesabrechnung über `GET /dashboard/api/grundabrechnung` mit `datum` und wahlweise `markt_test=kauf` oder `markt_test=verkauf`. Sie ergänzt simulierte abgeschlossene Handelsgeschäfte im Format von IMC v0.3.1. Die Option `markt_basis=beispiel` verwendet zwei feste Testkunden und liefert nur die Marktanteile. Im normalen Aufruf bleibt die Euro-Vorschau aus den OctoMesh-Tarifen separat.

| IMC-Handelsrichtung | Kundenzuordnung |
|---|---|
| `PLATFORM_SELLS` · Die EG kauft | Kosten proportional zum ungedeckten Verbrauch des Kunden. Dazu werden im selben Viertelstundenintervall Gesamtverbrauch `1-1:1.9.0 G.01` und Deckung `1-1:2.9.0 G.03` verglichen. |
| `PLATFORM_BUYS` · Die EG verkauft | Erlös proportional zum gemessenen Überschuss des Erzeugers im Register `1-1:2.9.0 P.01T`. |

Die Abrechnung bestimmt die Teilnahme jeder Viertelstunde nach ihrem Beginn anhand von OctoMesh `periods.timeRange`. Sobald Teilnahmezeiträume hinterlegt sind, gelten sie für den gewählten Tag unabhängig vom aktuellen Status des Zählpunkts. Bei `NEW` ohne Teilnahmezeitraum wird keine Messung erwartet. Bei Bestandszählpunkten ohne Teilnahmehistorie prüft die Abrechnung vorsorglich alle Viertelstunden.

Die Marktzuordnung verwendet vollständige L1/L2-Messreihen der gewählten Richtung. Fehlende oder ausgeschlossene Werte eines teilnehmenden Zählpunkts lassen die endgültige Zuordnung offen. Die Simulation kann den Testbetrag vorläufig auf Kunden mit vollständiger Messbasis verteilen. Ungeklärte Kundenzuordnungen, mehrdeutige Kundennummern und ein fehlendes positives Verteilungsgewicht lassen die Beträge offen. Abgerechnete Mengen und Preise stammen aus den einzelnen Abschlüssen, einschließlich Reserveanteil beim Einkauf. Die Summe der kaufmännisch gerundeten Geschäftsbeträge wird centgenau verteilt. Verbleibende Cent gehen nach größtem rechnerischem Rest an die Kunden, bei Gleichstand nach Kundennummer. Die Berechnung prüft Liefertag, Tagesposition, Gemeinschaft, Handelsrichtung, eindeutige Geschäfts-IDs und die Übereinstimmung von Betrag und Menge mal Preis.

Mit `markt_abschluss=true` prüft das Backend den Status über `GET /markets/{deliveryDate}`. Nach `SETTLED` lädt es über `GET /positions` die eigene abgerechnete Position für den Liefertag und über `GET /markets/{deliveryDate}/trades` deren Geschäfte. Der Abruf prüft die Gemeinschaft, Position, Richtung, den Liefertag und die gehandelte Menge gegen die Positionsmenge. Bei vollständigen Messreihen verteilt die Abrechnung die übermittelten Beträge centgenau. Der Abruf ist lesend und berechnet die Vorschau bei jeder Anfrage erneut. Bei einem offenen Markt, einem fehlgeschlagenen Abschluss oder einer ausstehenden eigenen Position erscheint eine Statusmeldung. [Aufgaben des EG-Teams](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#aufgaben-nach-meilenstein)

Bei bestätigter Position enthält die Antwort `positionsnetto_kwh` mit positivem Vorzeichen für `OFFER` und negativem Vorzeichen für `DEMAND`. `positionsvergleich` vergleicht diese eingereichte Menge mit der gespeicherten Ist-Nettoenergie für denselben Liefertag. `differenz_kwh` ist **Ist minus Position**. Die gehandelte Menge steht separat in `menge_kwh` und kann bei einer Teilzuteilung kleiner sein. Fehlt die vollständige Ist-Bilanz, enthält der Vergleich nur den entsprechenden Status.

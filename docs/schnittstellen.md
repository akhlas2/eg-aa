# Schnittstellen und Zugriffe

[Start](../README.md) · [Dashboard](dashboard.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Projektstand](projektstand.md)

## Inhaltsverzeichnis

- [EG-AA-API](#eg-aa-api)
- [Zugriffsmatrix](#zugriffsmatrix)
- [Einzelabrufe mit JSON](#einzelabrufe-mit-json)
- [Benutzer und Dienstzugriffe](#benutzer-und-dienstzugriffe)
- [Partnerzugänge im FH-Cluster vorbereiten](#partnerzugänge-im-fh-cluster-vorbereiten)
- [AIT liest die EG-Historie](#ait-liest-die-eg-historie)
- [EG-AA fragt eine Prognose an](#eg-aa-fragt-eine-prognose-an)
- [Position am IMC-Testmarkt](#position-am-imc-testmarkt)

## EG-AA-API

Die [interaktive API-Dokumentation](http://localhost:8000/docs) zeigt die im FastAPI-Schema veröffentlichten Routen, Eingaben, Zugriffsarten und Antworten. Portal- und mehrere Dashboard-Routen sind bewusst ausgeblendet. Mit **Try it out** und **Execute** kannst du eine echte Anfrage an die laufende App schicken. [OpenAPI als JSON](http://localhost:8000/openapi.json) enthält dieselbe Beschreibung in maschinenlesbarer Form für andere Teams und deren Testwerkzeuge. Datumsparameter verwenden ISO `JJJJ-MM-TT`.

Unter **Schemas** beschreiben `AITHistorie` und `AITTag` die freigegebenen Aggregate. `MessreihenAbfrage` beschreibt den JSON-Body des Einzelabrufs. `HTTPValidationError` und `ValidationError` beschreiben Eingabefehler.

## Zugriffsmatrix

### Rollen und Nachweise am 27.12.2026

| Identität | Grenze der Berechtigung |
|---|---|
| OctoMesh-Admin · `EnergyCommunityManagement` | EG-Übersicht und Abrechnung. Die Kundenverwaltung verlangt die persönliche OIDC-Sitzung. |
| OctoMesh-Mitglied · `EnergyCommunityReporting` | Nur serverseitig zugeordnete Zählpunkte. Ohne Zuordnung bleibt die Liste leer. |
| EG-AA-Kunde · Passwort und PostgreSQL | Interne Rolle Mitglied mit eigenem Kundenkonto. Tag, Monat und Jahr verwenden die Zuordnung der Sitzung. Keine allgemeinen Messreihenrechte. |
| Technischer EG-Dienst | Interner API-Key für die unten genannten Fachrouten. Keine persönliche Sitzung. |
| AIT-Dienstclient | Ausschließlich freigegebene EG-Tagessummen. Die Anerkennung der Client-ID-Prüfung als Pflichtrolle ist offen. |

[Lokale Rollen- und Mandantentests und Grenzen des FH-Nachweises](m3-testprotokoll.md#rollen-und-sitzungen). Das Team behält die separate Kundenanmeldung bei. Die Abweichung von Abschnitt 3 des INFRA-Servicekatalogs (OIDC ohne eigene Benutzerverwaltung) bleibt dokumentiert. Eine Freigabe durch das Security-Board ist nicht belegt.

### HTTP-Routen

Die [Ingress-Tabelle](fh-deployment.md#architektur-im-fh-cluster) zeigt, welche Routen von außen erreichbar sind. „Öffentlich“ bezeichnet hier die fehlende Anmeldepflicht innerhalb der Anwendung. Die Matrix umfasst die HTTP-Routen des EG-AA-Backends inklusive Swagger-Routen. **EG-Admin** und **Mitglied** bezeichnen serverseitig geprüfte Rollen. **Dashboard-Admin** umfasst zusätzlich die Adminansicht im lokalen Entwicklungsmodus, sofern keine Portal-Anmeldung eingerichtet ist.

| Methode und Pfad | Erforderlicher Zugriff | Daten und Aktion |
|---|---|---|
| `GET /dashboard` | Öffentlich | Statisches HTML. Die Daten lädt der Browser über getrennte, geschützte Aufrufe. |
| `GET /`, `GET /auth/login`, `GET /callback/` | Browserzugang; Callback mit gültiger Anmeldeanfrage | Startseite, Start der OctoMesh-Anmeldung und einmaliger Code-Tausch. |
| `GET /auth/session`, `POST /auth/logout` | Portalstatus bzw. Sitzung und gleicher Origin zur Abmeldung | Meldet verbleibende Sitzungsdauer in Millisekunden (`rest_ms`), Portalstatus, Anmeldelink, Rolle, Anzeigenamen und lokalen Testmarktstatus. Die Abmeldung beendet die Sitzung und leitet nur OIDC-Benutzer zur OctoMesh-Abmeldung weiter. |
| `POST /auth/kunde`, `POST /auth/kunde/passwort` | Gleicher Origin und `X-EG-AA-Action: 1` | Anmeldung mit Kundennummer und Passwort. Änderung nur mit Kundensitzung und aktuellem Passwort. |
| `GET /dashboard/api/kundenkonten`, `POST /dashboard/api/kundenkonten` | Persönliche OIDC-Admins | Bestehende Kunden anzeigen und Portalzugänge verwalten. POST erfordert gleichen Origin und `X-EG-AA-Action: 1`. |
| `GET /docs`, `GET /docs/oauth2-redirect`, `GET /redoc`, `GET /openapi.json` | Öffentlich | Interaktive Dokumentation, Swagger-Hilfsseite und API-Schema. Die Authentifizierung gilt an der aufgerufenen Fachroute. |
| `GET /healthz`, `GET /readyz` | Öffentlich | Prozessstatus bzw. OctoMesh-Bereitschaft. |
| `GET /datenqualitaet/test` | Öffentlich | Frühere Rechenhilfe. Verarbeitet nur Datum und übergebene Anzahl. Ruft keine Messwerte ab. |
| `GET /eg/tagessummen`, `GET /tagessummen` | Technischer `X-API-Key` | Aggregierte Registerwerte aus OctoMesh, bis zu 31 Tage. `/tagessummen` ist der frühere Kompatibilitätspfad. |
| `GET /eg/tagesbilanz`, `GET /eg/datenqualitaet/gesamt` | Technischer `X-API-Key` | Tagesbilanz bzw. Qualität der Messreihen der EG. |
| `POST /eg/datenqualitaet` | Technischer `X-API-Key` | Qualität einer Messreihe im konfigurierten Mandanten. |
| `GET /eg/benutzer/datenqualitaet/gesamt` | EG-Admin | Qualität der Messreihen der gesamten Gemeinschaft. |
| `POST /eg/benutzer/datenqualitaet` | EG-Admin oder Mitglied mit serverseitig zugeordnetem Zählpunkt | Qualität genau einer Messreihe. Die Zuordnung wird vor dem Laden ihrer Zeitstempel geprüft. |
| `GET /ait/v1/tagessummen` | OctoMesh-Diensttoken für `eg-aa-ait` ohne angeforderten Scope | Vollständige freigegebene Tagesaggregate aus PostgreSQL bis D−2. Über FH-HTTPS erreichbar. |
| `GET /dashboard/api/uebersicht`, `GET /dashboard/api/datenqualitaet/zeitraum` | Dashboard-Admin | Tagesansicht bzw. Tagesfolge mit Datenqualität direkt aus OctoMesh. Zeitraum mit `von` und `bis` inklusiv als NDJSON. |
| `GET /dashboard/api/importstatus`, `GET /dashboard/api/importlaeufe` | Dashboard-Admin | Importstand und Importprotokoll in PostgreSQL. |
| `GET /dashboard/api/nettoverlauf`, `GET /dashboard/api/monatsprofil` | Dashboard-Admin | Zeitraum-Auswertungen aus PostgreSQL für 30, 90, 365 Tage oder alle gespeicherten Daten. |
| `GET /dashboard/api/mein-tag?datum=2026-12-10` | EG-AA-Kundensitzung | Eigene Anlagen, Tagessummen, Tarifvorschau und Viertelstunden je teilnehmendem Zählpunkt. Nur `datum` ist zulässig. Die Kundenzuordnung kommt aus der Sitzung. Die Antwort wird mit `Cache-Control: no-store` ausgeliefert. |
| `GET /dashboard/api/mein-zeitraum?datum=2026-12-10&zeitraum=monat` | EG-AA-Kundensitzung | Kalendermonat (`monat`) oder Kalenderjahr (`jahr`) des Datums. Eigene Tagessummen aus PostgreSQL nach aktueller OctoMesh-Zuordnung und Prüfung von Teilnahme, Register, Messreihe und Qualität. Liefert den Stichtag, Mengen, Vorschau in Euro und Zeilen pro Tag oder Monat. Zusatzparameter und doppelte Parameter werden abgewiesen. `Cache-Control: no-store`. |
| `GET /dashboard/api/tagesprofil` | Dashboard-Admin | Bereits gespeicherte Viertelstundenwerte. |
| `POST /dashboard/api/tagesprofil` | Dashboard-Admin und `X-EG-AA-Action: 1` | Lädt fehlende Viertelstunden für einen Tag mit vollständigen Tagessummen nach. |
| `GET /dashboard/api/grundabrechnung` | Dashboard-Admin | Abrechnung für einen Liefertag. Optional Abschluss aus IMC lesen. Testgeschäfte und feste Beispielwerte sind dem lokalen Admin vorbehalten. |
| `POST /dashboard/api/grundabrechnung/kundenverlauf` | Dashboard-Admin | Liest den 30-Tage-Verlauf eines Kunden aus OctoMesh. |
| `GET /dashboard/api/prognose` | Dashboard-Admin | Liest den Status und das Ergebnis eines AIT-Auftrags. |
| `POST /dashboard/api/prognose` | Dashboard-Admin und `X-EG-AA-Action: 1` | Erstellt einen AIT-Prognoseauftrag. |
| `POST /dashboard/api/testmarkt`, `POST /dashboard/api/testmarkt/abschluss` | Dashboard-Admin, lokaler Testmarkt und `X-EG-AA-Action: 1` | Sendet eine Position bzw. schließt den lokalen Markt ab. Der Abschluss verlangt zusätzlich einen lokalen Loopback-Zugriff. |
| `GET /dashboard/api/messreihen` | Mitglied | Listet ausschließlich die Messreihen serverseitig zugeordneter Zählpunkte. |
| `GET /dashboard/api/demo/rolle`, `POST /dashboard/api/demo/rolle` | Demo, POST zusätzlich mit `X-EG-AA-Action: 1` | Liest die Vorführrolle oder wechselt sie. |
| `GET /dashboard/api/demo/messreihen` | Demo mit Mitgliedsrolle | Liefert die Messreihen des konfigurierten Demo-Zählpunkts. |

[Testnachweise für Dienstschlüssel und OpenAPI](../backend/test_tagesbilanz_api.py) · [Benutzerrechte](../backend/test_benutzer_api.py) · [Signierte Testtokens](../backend/test_oidc_api.py) · [Dashboard-Rollen](../backend/test_dashboard.py) · [AIT-Historie](../backend/test_ait_tagessummen.py) · [Grundabrechnung](../backend/test_grundabrechnung.py)

## Einzelabrufe mit JSON

Einzelne Messreihen werden mit `POST /eg/datenqualitaet` oder `POST /eg/benutzer/datenqualitaet` gelesen. In Swagger ist das Eingabeformat für beide Routen sichtbar. Das Beispiel verwendet eine Platzhalter-Kennung.

```json
{"datum":"2026-10-24","anker_id":"BEISPIEL-ANKER"}
```

Der Kundenverlauf verwendet `POST /dashboard/api/grundabrechnung/kundenverlauf` mit `datum` und `kundennummer` im JSON-Body. Alle drei Aufrufe lesen Daten und senden bei Erfolg `Cache-Control: no-store`. Die bisherigen GET-Einzelabrufe für Messreihen erhalten 405. Ein autorisierter GET-Aufruf der Grundabrechnung mit dem alten Parameter `kundennummer` erhält 422 mit einem Migrationshinweis. Die Tagesabrechnung ohne diesen Parameter bleibt per GET erreichbar.

Im lokalen Zugriffslog stehen die aktualisierten Aufrufpfade ohne Kundennummer und Messreihenkennung. In der FH-Umgebung müssen wir den Umgang mit Request-Bodys, Antworten und veralteten Aufrufen in Ingress, Logs und Dash0 prüfen.

## Benutzer und Dienstzugriffe

**Authorize** hinterlegt die Zugangsdaten für die nachfolgenden Swagger-Aufrufe. `EGAAApiKey` verwendet den lokalen `API_KEY` als Header `X-API-Key`. `EGAAUserToken` verwendet ein persönliches OIDC-Zugriffstoken und `AITTagessummen` ein dediziertes OctoMesh-Diensttoken. Bei den Bearer-Feldern ergänzt Swagger `Bearer` im HTTP-Header.

Bei der persönlichen FH-Anmeldung meldet sich der Browser mit dem Client `eg-aa-portal` über OctoMesh an. Das Backend tauscht den Code mit PKCE S256 und Client-Secret ein und prüft Signatur, Aussteller, Audience, Ablaufdatum und Nonce. Wenn Rollen nur über UserInfo geliefert werden, muss dort dieselbe Benutzer-ID (`sub`) stehen. Die Sitzung läuft im Backend, höchstens bis zum Ablauf des ID-Tokens bzw. eine Stunde. Der Browser erhält ein zufälliges HttpOnly-Cookie, am HTTPS-Portal zusätzlich mit Secure und Host-Präfix.

Die OctoMesh-Rolle `EnergyCommunityManagement` gibt die Adminansicht frei. `EnergyCommunityReporting` erlaubt die eingeschränkte Mitgliedsansicht. Ein Mitglied sieht nur die in `EG_OIDC_MITGLIEDER_DATEI` zu seiner Benutzer-ID zugeordneten Zählpunkte. Ohne Zuordnung bleibt die Liste leer. Konten ohne passende Rolle erhalten HTTP 403. `UserManagement` allein erteilt keine Dashboard-Rechte. [FH-Anleitung zum eigenen OIDC-Client](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/13-eigener-oidc-client.md)

Die folgende Konfiguration betrifft die bisherige Bearer-Prüfung für direkte API-Aufrufe. Browser-Sitzungen verwenden die `OIDC_*`-Variablen aus der [Betriebsanleitung](betrieb.md#konfiguration).

| Einstellungen | Bedeutung |
|---|---|
| `EG_OIDC_ISSUER`, `EG_OIDC_JWKS_URL` | HTTPS-Aussteller und Schlüssel-URL |
| `EG_OIDC_AUDIENCE`, `EG_OIDC_CLIENT_ID` | Erwartete API-Audience und Client-ID. Der Code verlangt unterschiedliche Werte. |
| `EG_OIDC_ADMIN_ROLLE`, `EG_OIDC_MITGLIED_ROLLE` | Erwartete Werte im Claim `role` |
| `EG_OIDC_MITGLIEDER_DATEI` | Geschützte lokale Zuordnung von Benutzer-ID zu Zählpunkt-`rtId` |

Der technische `X-API-Key`, das eingehende AIT-Diensttoken und die ausgehenden Partnerzugänge sind getrennt. Das AIT-Client-Secret wird nur beim Tokenabruf auf der Clientseite benötigt. Das Browser-JavaScript ruft die Dashboard-Routen und die Benutzer-API auf demselben Ursprung auf. [Backend-Konfiguration](betrieb.md#konfiguration)

## Partnerzugänge im FH-Cluster vorbereiten

Das FH-Manifest enthält optionale ConfigMap- und Secret-Referenzen für die ausgehenden AIT-/IMC-Zugriffe in `grp-eg-aa`. Die Referenzen sind am 12.12. im laufenden Backend vorhanden. Die ConfigMap `eg-aa-partner` fehlt. Für den Partnerlauf müssen beide Ziele und der jeweilige Zugang bestätigt und eingerichtet werden. Für den FH-Positionsversand fehlt zusätzlich Code. Am öffentlichen Backend-Host sind der [Health-Check](fh-deployment.md#öffentlicher-health-check) und der geschützte AIT-Historienabruf an separaten exakten Pfaden erreichbar.

| Richtung | FH-Konfiguration | Aktuell unterstützter Zugriff |
|---|---|---|
| AIT → EG-AA · eigene Historie | OctoMesh-Client `eg-aa-ait` im Mandanten `eg-aa` | Der Endpunkt prüft das signierte, ohne Scope angeforderte Diensttoken und die exakte Client-ID. [AIT-Übergabe](ait-tagessummen.md) |
| EG-AA → AIT · Prognose | `EG_AIT_URL` in der ConfigMap `eg-aa-partner`, `EG_AIT_API_KEY` im Secret `eg-aa-partner` | HTTPS mit Bearer-Zugang gemäß AIT-OpenAPI. |
| EG-AA → IMC · Markt und Abschlüsse | `EG_IMC_URL` und `EG_IMC_COMMUNITY_ID` in der ConfigMap `eg-aa-partner`, `EG_IMC_API_KEY` im Secret `eg-aa-partner` | HTTPS mit `X-API-Key` gemäß IMC v0.3.1. Der Live-Positionsversand bleibt ein eigener Umsetzungsschritt. |

Der INFRA-Servicekatalog vom 26.11.2026 nennt `<gruppe>-<dienst>.machasing.com` als Namensschema und OctoMesh Identity Client Credentials als Vorgabe für Dienstzugriffe. Der AIT-Vertrag verwendet einen Bearer-Header. Der vorliegende IMC-Vertrag beschreibt für Dienste API-Schlüssel. Die konkrete Authentisierung am jeweils zugewiesenen Dienst muss zu dieser Schnittstelle passen. Die AIT-OpenAPI-Datei nennt als Server nur `http://localhost:8080` und einen Bearer-API-Key je EG-Team. Der FH-Hostname ist in der IMC-OpenAPI-Datei ein Platzhalter. URLs und Gemeinschafts-ID gehören in die ConfigMap. Zugangsdaten gehören in das Secret.

Der erste FH-Test beginnt mit lesenden Aufrufen. AIT-Historie mit fehlendem und gültigem Zugang prüfen, die Erreichbarkeit der bestätigten Partnerziele aus dem Backend prüfen und bei IMC den zugewiesenen Markt und die eigene Gemeinschafts-ID prüfen. Den gemeinsamen Schreibtest erst mit dem vereinbarten Liefertag und der dafür vorgesehenen Versandfunktion durchführen.

## AIT liest die EG-Historie

`GET /ait/v1/tagessummen?von=…&bis=…&liefertag=…` nimmt den inklusiven historischen Zeitraum entgegen und prüft das OctoMesh-Diensttoken. Die Pflichtangabe `liefertag` begrenzt das Datenende auf **D−2**, also zwei Tage vor dem prognostizierten Liefertag. Der angefragte Zeitraum endet vor dem heutigen Wiener Liefertag.

Die Antwort enthält EG-Tagessummen in kWh, Zeitzone, tatsächlichen Datenstand und Angaben zu ausgelassenen Tagen. Sie enthält nur vollständige und plausible L1/L2-Tagesaggregate. Einzelne Zählpunkte und Kundenkennungen bleiben in der EG-Anwendung. Format und Zugriffskontrolle wurden lokal und über FH-HTTPS mit echten Diensttokens geprüft. Der gemeinsam bestätigte Datenabrufvertrag steht aus. [AIT-Übergabe und OpenAPI](ait-tagessummen.md)

## EG-AA fragt eine Prognose an

Der vorliegende Vertrag **AIT v1.0** (`AIT_OpenAPI_v1.0.yaml`) definiert `POST /v1/forecasts` mit `requestId`, `communityId` und `deliveryDay`. EG-AA verwendet eine stabile Auftrags-ID je Mandant und Liefertag. Die Anwendung ruft den Status über `GET /v1/forecasts/{requestId}` ab. Sie prüft die Identität des Auftrags und die D−2-Grenze im Ergebnis.

Der ausgehende Zugang verwendet `EG_AIT_URL` und `EG_AIT_API_KEY` als Bearer-Schlüssel. Der Simulator verwendet genau den Tag D−2 als Prognose für D. Ohne freigegebenen Datensatz meldet er FAILED. Die Base-URLs enden lokal auf `/ait` und `/imc`. Im gemeinsamen Lauf betreibt AIT das eigentliche Prognosemodell.

```mermaid
sequenceDiagram
    actor B as Lokaler Admin
    participant E as EG-AA auf 8000
    participant A as AIT-Simulator auf 8001
    participant M as IMC-Simulator auf 8001
    B->>E: Prognose für D anfordern
    E->>A: POST /v1/forecasts mit stabiler requestId
    A->>E: Genau D−2 mit lokalem Testschlüssel
    E-->>A: Freigegebene EG-Tagessummen
    A-->>E: PENDING beim ersten Auftrag
    B->>E: Status abrufen
    E->>A: GET /v1/forecasts/{requestId}
    A-->>E: DONE mit netKwh und dataUntil
    E-->>B: Position und Ist-Vergleich
    B->>E: Versand ausdrücklich auslösen
    E->>M: Markt lesen und Position mit Idempotency-Key senden
    M-->>E: Bestätigte Positions-ID
    B->>E: Testmarkt abschließen und Abrechnung öffnen
    E->>M: Abschluss auslösen, Position und Geschäfte lesen
    E-->>B: Marktanteile und Ist-Abweichung
```

Die Dashboard-Antwort enthält bei fertiger Prognose auch `ist_vergleich`. Sie liest die vollständige Netto-Tagesbilanz des angefragten Liefertags aus PostgreSQL und liefert `ist_kwh`, die Richtung `ist_position`, die Differenz `differenz_kwh` (Ist minus Prognose) und `absolute_abweichung_kwh`. Bei fehlenden, unvollständigen oder momentan nicht abrufbaren Ist-Daten enthält der Vergleich nur den passenden Status. Die eigenständige Positionsableitung verwendet weiterhin den Prognosewert.

## Position am IMC-Testmarkt

Für den vorliegenden Vertrag **IMC v0.3.1** (`IMC_OpenAPI_v0.3.1.yaml`) bildet EG-AA die Tagesposition aus AITs prognostiziertem `netKwh`. Positiv ergibt `OFFER`, negativ `DEMAND`. Die absolute Menge wird auf drei Nachkommastellen in kWh gerundet. Bei null wird keine Position erzeugt.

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

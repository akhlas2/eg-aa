# OWASP ASVS 5.0.0 · Level-1-Matrix für EG-AA

[Sicherheitsmodell](sicherheit.md) · [Architektur](architektur.md) · [Projektstand](projektstand.md)

**Prüfstand 04.12.2026 · Codebasis `17c1853` mit der lokalen Umstellung der Einzelabrufe.** Die Matrix erfasst alle 70 Level-1-Anforderungen der Version 5.0.0. Die offizielle OWASP-CSV und das Labor-PDF wurden auf Übereinstimmung der IDs geprüft. Bewertet sind EG-AA-Webanwendung, Backend, Importer und die zugehörigen FH-Vorbereitungen. Der FH-Identitätsdienst und die Partnerplattformen sind eigenständig betriebene Dienste. Bei Anforderungen an ihren Betrieb nennt die Matrix den benötigten Nachweis. [OWASP ASVS 5.0.0](https://asvs.owasp.org/) · [Anforderungsliste der Version 5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv)

| Status | Bedeutung |
|---|---|
| Belegt | Für den angegebenen Umfang liegt ein passender Code-, Dokumentations- oder Testnachweis vor. |
| Teil | Ein konkreter Teil ist belegt. Die Zeile nennt den noch fehlenden Nachweis. |
| Offen | Prüfung, Entscheidung oder Zielkonfiguration steht aus. |
| Abweichung | Die aktuelle Umsetzung erfüllt einen konkreten Teil der Anforderung noch nicht. |
| Delegiert | Die Prüfung betrifft den vorgesehenen FH-Identitätsdienst. Anwendbarkeit und Nachweis mit dessen Betrieb klären. |
| Entfällt | Der beschriebene Mechanismus fehlt im geprüften Funktionsumfang. Bei dessen Einführung neu bewerten. |

Die lokale Suite bestand mit **160 Tests** einschließlich des PostgreSQL-Nachmeldetests. Zur Wiederholung in WSL aus dem EG-AA-Verzeichnis `EG_M4_POSTGRES_TEST=1 .venv/bin/python -m pytest -q backend` ausführen. Die Matrix enthält **10 belegte, 22 teilweise belegte, 10 offene und 2 abweichende Anforderungen**, dazu **17 delegierte und 9 entfallende**. Die FH-Nachweise zu Anwendung, Ingress und Browser-Login stehen aus. [Lokale Testanleitung](betrieb.md#tests-und-fehlerdiagnose)

## V1 und V2 · Ausgabe, Validierung und Fachlogik

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-1.2.1 | Ausgabe passend zum HTML-, HTTP- oder JSON-Kontext behandeln | Teil | Dashboard baut Textknoten, FastAPI serialisiert JSON. Die dynamischen SVG-Attribute und HTTP-Header in der gesamten Ausgabe prüfen. |
| v5.0.0-1.2.2 | Dynamische URLs sicher zusammensetzen | Teil | Dashboard nutzt `URLSearchParams`. Partnerpfade verwenden typisierte Daten und UUIDs. Alle übrigen URL-Pfade und die HTTPS-Vorgaben für konfigurierte OctoMesh-Ziele prüfen. |
| v5.0.0-1.2.3 | JSON und dynamisches JavaScript strukturiert ausgeben | Belegt | Dashboard-Skripte stammen aus einer festen HTML-Datei. Responses verwenden FastAPI-Serialisierung oder für den Tagesstream `json.dumps`. Das Dashboard liest Daten über Fetch. |
| v5.0.0-1.2.4 | SQL und GraphQL mit gebundenen Datenparametern verwenden | Teil | PostgreSQL verwendet gebundene Parameter. OctoMesh-Abfragen verwenden feste Dokumente und bei dynamischen Filtern Variablen. Vollständigen Abgleich aller produktiven Aufrufstellen dokumentieren. |
| v5.0.0-1.2.5 | Eingaben vom Shell-Aufruf trennen | Entfällt | Webanfragen lösen keine Betriebssystembefehle aus. Betriebs- und Restore-Skripte werden separat aufgerufen. |
| v5.0.0-1.3.1 | Eingeliefertes HTML für Rich Text bereinigen | Entfällt | EG-AA bietet keine Rich-Text-Eingabe und rendert Fachwerte als Text. |
| v5.0.0-1.3.2 | Dynamische Codeausführung vermeiden | Belegt | Anwendungscode und Dashboard wurden auf dynamische Codeauswertung geprüft. Stammdaten und Partnerantworten werden als Daten ausgewertet. |
| v5.0.0-1.5.1 | XML-Parser restriktiv konfigurieren | Entfällt | Keine XML-Eingabe oder XML-Verarbeitung in den geprüften Anwendungspfaden. Das Dashboard erzeugt seine SVG-Elemente im DOM. |
| v5.0.0-2.1.1 | Eingaberegeln dokumentieren | Teil | OpenAPI und Schnittstellendokumentation beschreiben öffentliche Fachrouten. Regeln für interne Dashboard-Parameter und für die Partnerantworten im Prüfkatalog ergänzen. |
| v5.0.0-2.2.1 | Sicherheits- und fachrelevante Eingaben validieren | Teil | Tests prüfen Datumswahl, Prognose-Stichtag D−2 und Marktgeschäfte. Vollständigkeit für alle Parameter der Abrechnung, Importaktionen und Partnerantworten prüfen. [Datumsgrenzen](../backend/test_tagesbilanz_api.py) · [Marktabrechnung](../backend/test_marktabrechnung.py) |
| v5.0.0-2.2.2 | Validierung im Backend durchsetzen | Belegt | Die vorhandenen FastAPI-Routen und Partnerclient-Tests prüfen die relevanten Eingaben am Server. [Dashboard-Tests](../backend/test_dashboard.py) · [Partner-Tests](../backend/test_partner.py) |
| v5.0.0-2.3.1 | Fachschritte in der vorgesehenen Reihenfolge ausführen | Teil | Versand setzt abgeschlossene Prognose und offenen Markt voraus. Abrechnung prüft abgeschlossenen Markt und eigene Position. Der lokale Ablauf ist gemeinschaftsbezogen. Zuständigkeit und Zuordnung privilegierter Schritte im FH-Ablauf belegen. [Partnerclient](../backend/partner.py) · [IMC-Tests](../backend/test_imc_abschluss.py) |

## V3 bis V5 · Browser, HTTP und Dateien

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-3.2.1 | Auslieferung im vorgesehenen Browserkontext prüfen | Teil | HTTP-Stichprobe zeigt passende Medientypen für HTML, JSON und NDJSON. Schutz gegen falsche Inhaltserkennung und Browserkontext für FH-API, Docs und Dashboard prüfen. |
| v5.0.0-3.2.2 | Fremde Inhalte als Text ausgeben | Belegt | Dashboard verwendet `textContent`, Textknoten und DOM-APIs für dynamische Werte. [Dashboard-Quellcode](../frontend/index.html) |
| v5.0.0-3.3.1 | Sichere Cookie-Attribute und Namenspräfix | Abweichung | Das lokale Rollen-Cookie nutzt `HttpOnly` und `SameSite=Strict`, ohne `Secure` und Präfix. Es gehört zum lokalen HTTP-Entwicklungsmodus. Für FH das tatsächliche Anmelde-Cookie prüfen und die lokale Ausnahme dokumentieren. [Demo-Sitzung](../backend/dashboard_demo.py) |
| v5.0.0-3.4.1 | HSTS für den HTTPS-Browserzugang | Teil | Am aktiven FH-Host liefern `/healthz` (200) und der gesperrte Pfad `/dashboard` (404) HSTS mit `max-age=31536000; includeSubDomains`. Den authentifizierten Dashboard-Zugang nach der OIDC-Anbindung prüfen. |
| v5.0.0-3.4.2 | CORS-Freigaben auf erlaubte Ursprünge begrenzen | Entfällt | Dashboard und Daten-API verwenden denselben Ursprung. Die Anwendung setzt lokal keine CORS-Freigaben. Bei FH-Ingress und Login-Konfiguration erneut abgleichen. |
| v5.0.0-3.5.1 | Zustandsändernde Browseraufrufe absichern | Teil | Prognose, Profilnachimport und Testmarkt verlangen einen zusätzlichen Aktionsheader. Die Schutzwirkung mit der späteren FH-Sitzung und ihren Herkunftsregeln prüfen. [Nachimport-Test](../backend/test_monatsprofil.py) |
| v5.0.0-3.5.2 | Preflight-Schutz bei darauf gestützter Architektur prüfen | Entfällt | Es gibt derzeit keine CORS-Freigabe als Zugangsmodell. Falls die FH-Anbindung Preflight als Sicherheitskontrolle nutzt, neu bewerten. |
| v5.0.0-3.5.3 | Schreibaktionen über ändernde HTTP-Methoden ausführen | Teil | Nachimport, Testpositionsversand, Testmarktschluss und Prognoseanlage sind POST-Vorgänge. Einen vollständigen Abgleich der Routen und Nebenwirkungen vor dem Rollout dokumentieren. |
| v5.0.0-4.1.1 | Passende Medientypen und Zeichencodierung liefern | Teil | Lokal liefern Dashboard, Health, OpenAPI, Importstatus und Qualitätsstream passende Medientypen. Alle weiteren Routen, Fehlerantworten und Zeichenkodierung gemäß dem jeweiligen Medientyp prüfen. |
| v5.0.0-4.4.1 | WebSockets über TLS betreiben | Entfällt | EG-AA verwendet HTTP und einen NDJSON-Stream für die Zeitraumprüfung. Es gibt keine WebSocket-Verbindung. |
| v5.0.0-5.2.1 | Dateiupload-Größe begrenzen | Entfällt | EG-AA nimmt keine Dateiuploads über die Anwendung an. |
| v5.0.0-5.2.2 | Endung und Inhalt hochgeladener Dateien abgleichen | Entfällt | EG-AA nimmt keine Dateien über einen Upload-Endpunkt an. |
| v5.0.0-5.3.1 | Hochgeladene oder erzeugte öffentliche Dateien von der Ausführung ausschließen | Entfällt | Es gibt keinen durch Webeingaben befüllten öffentlichen Dateispeicher. |
| v5.0.0-5.3.2 | Dateipfade aus vertrauenswürdigen Angaben bilden | Belegt | Dashboard-Dateipfad ist fest vorgegeben. Die Mitgliedszuordnungsdatei kommt aus serverseitiger Konfiguration. Eine Benutzer-ID wird erst nach dem Lesen als Schlüssel in der Zuordnung verwendet. [Authentifizierung](../backend/auth.py) |

## V6 und V7 · Anmeldung und Sitzungen

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-6.1.1 | Schutz der Anmeldung und Umgang mit Fehlversuchen dokumentieren | Delegiert | Für den vorgesehenen Identitätsdienst Anmelderichtlinie und Zuständigkeit erfragen. Bei EG-AA die Begrenzung technischer Authentifizierungsanfragen separat prüfen. |
| v5.0.0-6.2.1 | Mindestlänge für selbst gesetzte Passwörter | Delegiert | FH-Identitätsdienst betreibt Passwortprüfung. Richtlinie für diesen Client bestätigen. |
| v5.0.0-6.2.2 | Passwortänderung ermöglichen | Delegiert | Vorgesehenen Weg beim Identitätsdienst dokumentieren. |
| v5.0.0-6.2.3 | Aktuelles Passwort bei der Änderung prüfen | Delegiert | Regel im Identitätsdienst bestätigen. |
| v5.0.0-6.2.4 | Häufig genutzte Passwörter abweisen | Delegiert | Richtlinie für Registrierung und Passwortwechsel beim Identitätsdienst bestätigen. |
| v5.0.0-6.2.5 | Zeichenwahl ohne erzwungene Zeichengruppen | Delegiert | Richtlinie des Identitätsdienstes prüfen. |
| v5.0.0-6.2.6 | Passwortfeld beim Eingeben maskieren | Delegiert | Anmeldeoberfläche des vorgesehenen Identitätsdienstes prüfen. |
| v5.0.0-6.2.7 | Einfügen und Passwortmanager unterstützen | Delegiert | Für die Anmeldeoberfläche des Identitätsdienstes bestätigen. |
| v5.0.0-6.2.8 | Passwort unverändert prüfen | Delegiert | Beim Identitätsdienst bestätigen. EG-AA verarbeitet Benutzer-Zugriffstokens. |
| v5.0.0-6.3.1 | Schutz gegen wiederholte fehlgeschlagene Anmeldungen durchsetzen | Delegiert | Nachweis der Schutzregeln beim Identitätsdienst einholen. Die technische API berücksichtigt zusätzlich die FH-Regeln für Anfragelimits. |
| v5.0.0-6.3.2 | Standardkonten ausschließen | Teil | EG-AA hat keine lokale Benutzerkonten-Datenbank. Der lokale Adminmodus ist ein Entwicklungszugang und wird in den FH-Manifesteinstellungen deaktiviert. Zielkonfiguration und Standardkonten der beteiligten Dienste prüfen. |
| v5.0.0-6.4.1 | Initialpasswörter oder Aktivierungscodes absichern | Delegiert | Ausstellungs- und Ablaufregeln beim Identitätsdienst klären, soweit diese Zugangsmethode vorgesehen ist. |
| v5.0.0-6.4.2 | Auf Passworthinweise und Sicherheitsfragen verzichten | Delegiert | Für den vorgesehenen Identitätsdienst bestätigen. |
| v5.0.0-7.2.1 | Sitzungs- und Benutzertokens vertrauenswürdig prüfen | Belegt | FastAPI prüft OIDC-Tokens und lokale Rollenzuordnung serverseitig. [Signierte Testtokens](../backend/test_oidc_api.py) · [Dashboard-Tests](../backend/test_dashboard.py) |
| v5.0.0-7.2.2 | Dynamische Benutzersitzungen verwenden | Teil | Benutzerrouten nehmen signierte Zugriffstokens an. Technische API-Schlüssel ersetzen keine Benutzeranmeldung. Die Erzeugung und Lebensdauer der späteren FH-Browsersitzung nachweisen. |
| v5.0.0-7.2.3 | Sitzungsreferenzen zufällig und je Sitzung eindeutig erzeugen | Abweichung | Lokaler Vorführmodus erzeugt zufällige Referenzen pro Rolle beim Prozessstart und verwendet sie für mehrere Browser. Für FH die tatsächlichen Sitzungsreferenzen und ihre Eindeutigkeit prüfen, falls Referenztokens eingesetzt werden. |
| v5.0.0-7.2.4 | Bei erneuter Anmeldung Sitzung erneuern und frühere beenden | Offen | FH-Browseranmeldung und Verhalten bei erneuter Anmeldung prüfen, sobald der Sitzungspfad festgelegt ist. |
| v5.0.0-7.4.1 | Abgelaufene oder beendete Sitzungen abweisen | Teil | Abgelaufene Bearer-Tokens erhalten lokal 401. Logout und Beendigung der FH-Sitzung sind offen. [Token-Tests](../backend/test_oidc_api.py) |
| v5.0.0-7.4.2 | Sitzungen für deaktivierte Konten beenden | Offen | Mit FH klären, wie Kontosperren bestehende Sitzungen und bereits ausgestellte Zugriffstokens betreffen. |

## V8 bis V10 · Rechte, Tokens und OAuth

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-8.1.1 | Funktions- und Objektzugriffsregeln dokumentieren | Belegt | Rollen, Objektzuordnung und die Zugriffsvorgaben aller aktuellen HTTP-Routen sind dokumentiert. Das FH-Rollenmapping bleibt Teil der Integrationsprüfung. [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) |
| v5.0.0-8.2.1 | Funktionen nur explizit berechtigten Rollen freigeben | Teil | Lokale Tests decken geschützte Dashboard- und AIT-Funktionen ab. Vollständige Routenmatrix für FH prüfen. Den alten öffentlichen Qualitäts-Testpfad dabei ausdrücklich bewerten. [Dashboard-Tests](../backend/test_dashboard.py) |
| v5.0.0-8.2.2 | Zugriff auf einzelne Datenobjekte autorisieren | Teil | Mitglied erhält die Qualität seines zugeordneten Zählpunkts. Fremde Punkte werden im Test abgewiesen. Zuordnung im FH-Betrieb und Ausgabe des eigenen IMC-Zugangs prüfen. [Benutzer-API](../backend/test_benutzer_api.py) |
| v5.0.0-8.3.1 | Berechtigungen serverseitig durchsetzen | Belegt | Rollen-, Objekt- und Dienstprüfungen liegen im Backend. Lokale Tests prüfen Ablehnungen vor dem Laden geschützter Daten. [Token-Tests](../backend/test_oidc_api.py) · [AIT-Tests](../backend/test_ait_tagessummen.py) |
| v5.0.0-9.1.1 | Integrität selbstenthaltener Tokens prüfen | Belegt | Signatur eines gültigen lokalen RS256-Tokens wird akzeptiert. Eine Signatur mit fremdem Schlüssel wird abgelehnt. [Token-Tests](../backend/test_oidc_api.py) |
| v5.0.0-9.1.2 | Nur fest zugelassene Tokenalgorithmen zulassen | Belegt | Header-Prüfung und Dekodierung erlauben im Backend ausschließlich RS256. [Authentifizierung](../backend/auth.py) |
| v5.0.0-9.1.3 | Token-Schlüssel ausschließlich aus vertrauenswürdigen Quellen laden | Teil | Schlüssel werden aus der konfigurierten HTTPS-JWKS-Adresse über die Schlüssel-ID ausgewählt. Erwarteten Aussteller und URL in der FH-Konfiguration sowie deren Erreichbarkeit belegen. |
| v5.0.0-9.2.1 | Zeitliche Gültigkeit von Tokens prüfen | Teil | Ablaufdatum ist Pflicht und ein abgelaufener Token wird abgewiesen. Einen gezielten Nachweis für vorzeitige Verwendung anhand von `nbf` ergänzen. |
| v5.0.0-10.4.1 | Registrierte Redirect-URIs exakt abgleichen | Delegiert | Registrierte URI und Vergleichsregel beim FH-Autorisierungsserver bestätigen. |
| v5.0.0-10.4.2 | Autorisierungscode einmalig verwenden | Delegiert | Einmalgebrauch und Widerrufsverhalten beim vorgesehenen Autorisierungsserver bestätigen. |
| v5.0.0-10.4.3 | Autorisierungscode kurz gültig halten | Delegiert | Für den vorgesehenen Code-Flow die konfigurierte Gültigkeitsdauer bestätigen. |
| v5.0.0-10.4.4 | Pro Client nur benötigte OAuth-Grants erlauben | Delegiert | Erlaubte Grants für die getrennten Benutzer- und Dienstclients beim Autorisierungsserver dokumentieren. |
| v5.0.0-10.4.5 | Erneute Verwendung eines Refresh-Tokens durch öffentliche Clients begrenzen | Delegiert | Zuerst klären, ob der FH-Client öffentlich ist und Refresh-Tokens erhält. Falls ja, die Schutzregel beim Autorisierungsserver bestätigen. |

## V11 bis V15 · Kryptografie, Transport, Betrieb und Datenschutz

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-11.3.1 | Schwache Verschlüsselungsmodi und Padding vermeiden | Offen | Kryptografische Schutzmechanismen der Zielumgebung mit INFRA erfassen. Die Token-Signatur wird separat unter V9 bewertet. |
| v5.0.0-11.3.2 | Nur zugelassene Verschlüsselungsverfahren und Modi einsetzen | Offen | Wirksame TLS- und gegebenenfalls Speicherverschlüsselung für die FH-Bereitstellung als Konfigurationsnachweis erfassen. |
| v5.0.0-11.4.1 | Zugelassene Hashfunktionen für Sicherheitszwecke verwenden | Teil | RS256 verwendet SHA-256. UUIDv5 dient einer reproduzierbaren fachlichen ID und trägt keine Authentifizierung. Kryptografische Verwendungen in Bibliotheken und FH-Konfiguration abgleichen. |
| v5.0.0-12.1.1 | Unterstützte TLS-Versionen der Zielumgebung prüfen | Offen | TLS-Mindestversion und bevorzugte Version am FH-Ingress ermitteln. Die lokale HTTP-Verbindung ist an Loopback gebunden. |
| v5.0.0-12.2.1 | Externe HTTP-Schnittstellen durchgängig über TLS anbinden | Teil | EG-AA verlangt für Partner außerhalb der lokalen Simulation HTTPS. Tatsächliche FH-Anbindung und alle OctoMesh-Ziele in der Betriebskonfiguration prüfen. |
| v5.0.0-12.2.2 | Vertrauenswürdige Zertifikate am externen Endpunkt verwenden | Offen | Zertifikatskette und Hostname am zugewiesenen FH-Endpunkt nach der Bereitstellung prüfen. |
| v5.0.0-13.4.1 | Versionsverwaltungsdaten aus der Bereitstellung ausschließen | Teil | Dockerfile übernimmt Backend- und Frontend-Dateien gezielt. Der Build-Kontext schließt `.git` aus. Das tatsächlich veröffentlichte Image prüfen. [Dockerfile](../backend/Dockerfile) · [Build-Kontext](../.dockerignore) |
| v5.0.0-14.2.1 | Vertrauliche Werte in Header oder Body übertragen | Teil | Schlüssel und Tokens stehen in Headern. Kundenverlauf und Messreihen-Einzelabrufe übertragen die Kennungen im JSON-Body. Im lokalen Browser und Zugriffslog erscheinen die Kennungen nicht in den neuen Aufrufpfaden. FH-Ingress und Dash0 auf sensible Inhalte in Headern, Bodys und historischen Aufrufpfaden prüfen. [Einzelabrufe](schnittstellen.md#einzelabrufe-mit-json) |
| v5.0.0-14.3.1 | Vertrauliche Daten beim Sitzungsende aus dem Browser entfernen | Offen | Der Rollenwechsel lädt die lokale Oberfläche neu. Für den FH-Login müssen Sitzungsende, DOM, Browsercache und Rücknavigation separat nachgewiesen werden. |
| v5.0.0-15.1.1 | Fristen für Sicherheitsupdates dokumentieren | Offen | Verantwortliche und nach Risiko gestaffelte Fristen für Pakete, Abhängigkeiten und Basisimages festhalten. |
| v5.0.0-15.2.1 | Abhängigkeiten innerhalb dieser Fristen halten | Offen | Für den verwendeten Stand ein Inventar direkter und indirekter Pakete sowie Images vorlegen. Abgleich gegen die vereinbarten Fristen dokumentieren. |
| v5.0.0-15.3.1 | Nur erforderliche Antwortfelder liefern | Teil | AIT-Aggregate sind typisiert und liefern keine Kundendaten. Dashboard, technische Endpunkte und Health-Antworten auf notwendige Felder je Rolle prüfen. [AIT-Tests](../backend/test_ait_tagessummen.py) |

V16 und V17 enthalten in Version 5.0.0 keine Level-1-Anforderungen. Protokollierung und Fehlerverhalten bleiben aus dem STRIDE-Modell eigenständige Arbeitsaufgaben. [STRIDE-Modell](sicherheit.md#stride-bedrohungsmodell-v1)

## Nachweis vom 07.12.2026

Die spätere FH-Prüfung bestätigt die Mitglieds- und Adminrechte der separaten Rollen-Demo sowie die Prüfung des technischen Dienstschlüssels am regulären FH-Backend. Die historische Einstufung der Matrix bleibt nachvollziehbar. Die Prüfung mit echten FH-Identitäten, die OIDC-Sitzung und die Einsicht ins Dash0-Dataset stehen aus. Die aktuelle Backend-Suite umfasst 163 bestandene Tests. [M3-Testprotokoll](m3-testprotokoll.md)

## Nächste Prüfungen

1. **Mit INFRA und Security-Board.** Zielwerte für Login, Rollen, Sitzung, Logout, HTTPS, Header und Protokollierung abstimmen. Die Zugriffsmatrix anschließend mit den vorgesehenen FH-Identitäten in der Zielumgebung prüfen.
2. **Für die Abgabe.** Die Befunde zu Abhängigkeiten, zur Datenminimierung und zu delegierten Kontrollen mit Zuständigkeit, Prüfdatum und Nachweis aktualisieren. Bei neuen Funktionen die Anwendbarkeit erneut prüfen.

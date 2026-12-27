# OWASP ASVS 5.0.0 · Level-1-Matrix für EG-AA

[Sicherheitsmodell](sicherheit.md) · [Architektur](architektur.md) · [Projektstand](projektstand.md)

**Abgleich 27.12.2026** · Grundlage ist die [Matrix vom 04.12.](https://github.com/akhlas2/eg-aa/blob/ce94e09/docs/asvs-level-1.md) mit 70 Anforderungen. Die offizielle OWASP-CSV und das Labor-PDF wurden auf Übereinstimmung der IDs geprüft. Bewertet sind EG-AA-Webanwendung, Backend, Importer und die zugehörigen FH-Manifeste. Der FH-Identitätsdienst und die Partnerplattformen sind eigenständig betriebene Dienste. Bei Anforderungen an ihren Betrieb nennt die Matrix den benötigten Nachweis. [OWASP ASVS 5.0.0](https://asvs.owasp.org/) · [Anforderungsliste der Version 5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv)

| Status | Bedeutung |
|---|---|
| Belegt | Für den angegebenen Umfang liegt ein passender Code-, Dokumentations- oder Testnachweis vor. |
| Teil | Ein konkreter Teil ist belegt. Die Zeile nennt den noch fehlenden Nachweis. |
| Offen | Prüfung, Entscheidung oder Zielkonfiguration steht aus. |
| Abweichung | Die aktuelle Umsetzung erfüllt einen konkreten Teil der Anforderung noch nicht. |
| Delegiert | Die Prüfung betrifft den vorgesehenen FH-Identitätsdienst. Anwendbarkeit und Nachweis mit dessen Betrieb klären. |
| Entfällt | Der beschriebene Mechanismus fehlt im geprüften Funktionsumfang. Bei dessen Einführung neu bewerten. |

Die Matrix dokumentiert einzelne Nachweise und offene Kontrollen. Sie ist keine Zertifizierung. [Aktueller Prüflauf und Grenzen](m3-testprotokoll.md#prüfung-am-27122026) · [Diensttoken ohne Empfängerbindung](sicherheit.md#dienstidentitäten)

**70 Kontrollen** · 17 Belegt · 4 Delegiert · 10 Entfällt · 6 Offen · 33 Teil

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
| v5.0.0-3.3.1 | Sichere Cookie-Attribute und Namenspräfix | Teil | Portal-Cookie mit HttpOnly und SameSite=Lax, in FH Secure und Host-Präfix. Lokales HTTP ohne Secure. [Cookie-Test](../backend/test_portal_oidc.py) und Live-Browserprüfung getrennt bewerten. |
| v5.0.0-3.4.1 | HSTS für den HTTPS-Browserzugang | Teil | HSTS am Backend-Host historisch geprüft. Portal einschließlich angemeldeter Sitzung separat nachweisen. |
| v5.0.0-3.4.2 | CORS-Freigaben auf erlaubte Ursprünge begrenzen | Entfällt | Dashboard und Daten-API verwenden denselben Ursprung. Die Anwendung setzt lokal keine CORS-Freigaben. Bei FH-Ingress und Login-Konfiguration erneut abgleichen. |
| v5.0.0-3.5.1 | Zustandsändernde Browseraufrufe absichern | Teil | Aktionsheader für Prognose, Profilnachimport und Testmarkt. Origin-Prüfung bei Logout. Browserprüfungen im FH-Betrieb ergänzen. |
| v5.0.0-3.5.2 | Preflight-Schutz bei darauf gestützter Architektur prüfen | Entfällt | Es gibt derzeit keine CORS-Freigabe als Zugangsmodell. Falls die FH-Anbindung Preflight als Sicherheitskontrolle nutzt, neu bewerten. |
| v5.0.0-3.5.3 | Schreibaktionen über ändernde HTTP-Methoden ausführen | Teil | Nachimport, Testpositionsversand, Testmarktschluss und Prognoseanlage sind POST-Vorgänge. Einen vollständigen Abgleich der Routen und Nebenwirkungen vor dem Rollout dokumentieren. |
| v5.0.0-4.1.1 | Passende Medientypen und Zeichencodierung liefern | Teil | Lokal liefern Dashboard, Health, OpenAPI, Importstatus und Qualitätsstream passende Medientypen. Alle weiteren Routen, Fehlerantworten und Zeichenkodierung gemäß dem jeweiligen Medientyp prüfen. |
| v5.0.0-4.4.1 | WebSockets über TLS betreiben | Entfällt | EG-AA verwendet HTTP und einen NDJSON-Stream für die Zeitraumprüfung. Es gibt keine WebSocket-Verbindung. |
| v5.0.0-5.2.1 | Dateiupload-Größe begrenzen | Entfällt | EG-AA nimmt keine Dateiuploads über die Anwendung an. |
| v5.0.0-5.2.2 | Endung und Inhalt hochgeladener Dateien abgleichen | Entfällt | EG-AA nimmt keine Dateien über einen Upload-Endpunkt an. |
| v5.0.0-5.3.1 | Hochgeladene oder erzeugte öffentliche Dateien von der Ausführung ausschließen | Entfällt | Es gibt keinen durch Webeingaben befüllten öffentlichen Dateispeicher. |
| v5.0.0-5.3.2 | Dateipfade aus vertrauenswürdigen Angaben bilden | Belegt | Dashboard-Dateipfad ist fest vorgegeben. Die Mitgliedszuordnungsdatei kommt aus serverseitiger Konfiguration. Eine Benutzer-ID wird erst nach dem Lesen als Schlüssel in der Zuordnung verwendet. [Authentifizierung](../backend/auth.py) |

## V6 und V7 · Anmeldung und Sitzungen

Prüfumfang vom 27.12.2026 für [EG-AA-Kundenkonten](sicherheit.md#eg-aa-kundenkonten). Die Passwortregeln für persönliche FH-Identitäten bleiben beim Identitätsdienst. [Tests im lokalen und im FH-Modus](../backend/test_kundenverwaltung.py).

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-6.1.1 | Schutz der Anmeldung und Umgang mit Fehlversuchen dokumentieren | Teil | Fünf Fehlversuche je Konto, 30 insgesamt pro Minute im Backend-Prozess. |
| v5.0.0-6.2.1 | Mindestlänge für selbst gesetzte Passwörter | Belegt | Backend verlangt 15 bis 128 Zeichen. Ein zu kurzes Passwort wird mit 400 abgelehnt. |
| v5.0.0-6.2.2 | Passwortänderung ermöglichen | Belegt | Freiwilliger Wechsel im Test mit temporärer Tabelle. Das neue Passwort funktioniert, das alte wird abgelehnt. |
| v5.0.0-6.2.3 | Aktuelles Passwort bei der Änderung prüfen | Belegt | Aktives Kundenkonto, bisheriges und bestätigtes neues Passwort erforderlich. Falsches bisheriges Passwort ergibt 401. |
| v5.0.0-6.2.4 | Häufig genutzte Passwörter abweisen | Belegt | [9.728 lokale Vergleichswerte](sicherheit.md#eg-aa-kundenkonten), Abweisung beim Wechsel und erneute Generierung bei Treffern getestet. |
| v5.0.0-6.2.5 | Zeichenwahl ohne erzwungene Zeichengruppen | Teil | Keine Zeichengruppen vorgeschrieben. Reine Leerzeichen sind ausgeschlossen. |
| v5.0.0-6.2.6 | Passwortfeld beim Eingeben maskieren | Teil | Passwortfelder sind maskiert. Admins können das erzeugte Passwort im Dialog anzeigen. |
| v5.0.0-6.2.7 | Einfügen und Passwortmanager unterstützen | Teil | Einfügen ist möglich. Autocomplete ist gesetzt. Passwortmanager separat testen. |
| v5.0.0-6.2.8 | Passwort unverändert prüfen | Belegt | Der Server prüft die vollständigen UTF-8-Bytes mit scrypt. Die Längengrenze weist überlange Eingaben zurück. Der Leerraumtest verändert das gespeicherte Passwort nicht. |
| v5.0.0-6.3.1 | Schutz gegen wiederholte fehlgeschlagene Anmeldungen durchsetzen | Teil | Fünf Fehlversuche je Konto und 30 insgesamt pro Minute. 429 und Freigabe nach 60 Sekunden lokal belegt. Zähler gelten nur im laufenden Prozess. |
| v5.0.0-6.3.2 | Standardkonten ausschließen | Teil | Keine vorkonfigurierten Kundenkonten. Admin legt jeden Zugang einzeln an. |
| v5.0.0-6.4.1 | Initialpasswörter oder Aktivierungscodes absichern | Teil | Start- und Resetpasswörter laufen nach fünf Kalendermonaten ab. Mehrfachnutzung bis zum Ablauf bleibt möglich. Die kurze Frist oder der Einmalgebrauch gemäß ASVS ist damit nicht vollständig belegt. |
| v5.0.0-6.4.2 | Auf Passworthinweise und Sicherheitsfragen verzichten | Teil | Keine Passworttipps oder Sicherheitsfragen. Zurücksetzen durch den Admin nach Identitätsprüfung. |
| v5.0.0-7.2.1 | Sitzungs- und Benutzertokens vertrauenswürdig prüfen | Belegt | FastAPI prüft OIDC-Tokens und lokale Rollenzuordnung serverseitig. [Signierte Testtokens](../backend/test_oidc_api.py) · [Dashboard-Tests](../backend/test_dashboard.py) |
| v5.0.0-7.2.2 | Dynamische Benutzersitzungen verwenden | Belegt | Server hält die Sitzung bis zum ID-Token-Ablauf oder maximal eine Stunde. [Portal](../backend/portal_oidc.py) |
| v5.0.0-7.2.3 | Sitzungsreferenzen zufällig und je Sitzung eindeutig erzeugen | Teil | Zufällige Referenz pro Portal-Login. Im getrennten lokalen Demomodus teilt sich eine Rolle die beim Start erzeugte Referenz. Dieser Modus ist in FH aus. |
| v5.0.0-7.2.4 | Bei erneuter Anmeldung Sitzung erneuern und frühere beenden | Teil | Callback entfernt die referenzierte Sitzung und erzeugt eine neue. Wiederanmeldung mit zwei Browserfenstern in FH prüfen. |
| v5.0.0-7.4.1 | Abgelaufene oder beendete Sitzungen abweisen | Teil | Kundenzugriff mit abgelaufener Sitzung sowie nach Logout lokal abgewiesen. Browser-Rücknavigation in FH noch offen. |
| v5.0.0-7.4.2 | Sitzungen für deaktivierte Konten beenden | Teil | EG-AA-Sperre beendet Kundensitzungen. Verhalten bei Sperre des FH-Kontos separat prüfen. |

[Testprotokoll für Rollen und Sitzungen](m3-testprotokoll.md#rollen-und-sitzungen). V6 bewertet die EG-AA-Konten. Die Aussagen zur Passwortänderung stützen sich auf [Servervalidierung](../backend/kunden_lokal.py) und [PostgreSQL-Test](../backend/test_kundenverwaltung.py). Der FH-Host im TestClient wird lokal simuliert.

## V8 bis V10 · Rechte, Tokens und OAuth

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-8.1.1 | Funktions- und Objektzugriffsregeln dokumentieren | Belegt | Rollen, Objektzuordnung und die Zugriffsvorgaben aller aktuellen HTTP-Routen sind dokumentiert. Das FH-Rollenmapping bleibt Teil der Integrationsprüfung. [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) |
| v5.0.0-8.2.1 | Funktionen nur explizit berechtigten Rollen freigeben | Teil | Lokale Tests decken geschützte Dashboard- und AIT-Funktionen ab. Vollständige Routenmatrix für FH prüfen. Den alten öffentlichen Qualitäts-Testpfad dabei ausdrücklich bewerten. [Dashboard-Tests](../backend/test_dashboard.py) |
| v5.0.0-8.2.2 | Zugriff auf einzelne Datenobjekte autorisieren | Teil | Eigene Anlagen und getrennte Kundenkonten lokal geprüft. Fremde Zählpunkte werden abgewiesen. Reale FH-Mitgliedszuordnung und eigener IMC-Zugang bleiben offen. |
| v5.0.0-8.3.1 | Berechtigungen serverseitig durchsetzen | Belegt | Rollen-, Objekt- und Dienstprüfungen liegen im Backend. Lokale Tests prüfen Ablehnungen vor dem Laden geschützter Daten. [Token-Tests](../backend/test_oidc_api.py) · [AIT-Tests](../backend/test_ait_tagessummen.py) |
| v5.0.0-9.1.1 | Integrität selbstenthaltener Tokens prüfen | Belegt | Signatur eines gültigen lokalen RS256-Tokens wird akzeptiert. Eine Signatur mit fremdem Schlüssel wird abgelehnt. [Token-Tests](../backend/test_oidc_api.py) |
| v5.0.0-9.1.2 | Nur fest zugelassene Tokenalgorithmen zulassen | Belegt | Header-Prüfung und Dekodierung erlauben im Backend ausschließlich RS256. [Authentifizierung](../backend/auth.py) |
| v5.0.0-9.1.3 | Token-Schlüssel ausschließlich aus vertrauenswürdigen Quellen laden | Teil | Für Portal und AIT ist der FH-Issuer fest vorgegeben. AIT-Zugang mit echten Schlüsseln geprüft. Die separate Benutzer-Bearer-Konfiguration bleibt in FH offen. |
| v5.0.0-9.2.1 | Zeitliche Gültigkeit von Tokens prüfen | Belegt | Abgelaufene und noch nicht gültige Tokens ergeben 401. Lokale Tests für [Portal](../backend/test_portal_oidc.py), [Benutzer-API](../backend/test_oidc_api.py) und [AIT](../backend/test_ait_tagessummen.py) prüfen jeweils `exp` und `nbf`. |
| v5.0.0-10.4.1 | Registrierte Redirect-URIs exakt abgleichen | Delegiert | Registrierte URI und Vergleichsregel beim FH-Autorisierungsserver bestätigen. |
| v5.0.0-10.4.2 | Autorisierungscode einmalig verwenden | Delegiert | Einmalgebrauch und Widerrufsverhalten bei OctoMesh bestätigen. |
| v5.0.0-10.4.3 | Autorisierungscode kurz gültig halten | Delegiert | Für den Portal-Code-Flow die konfigurierte Gültigkeitsdauer bestätigen. |
| v5.0.0-10.4.4 | Pro Client nur benötigte OAuth-Grants erlauben | Delegiert | Erlaubte Grants für die getrennten Benutzer- und Dienstclients beim Autorisierungsserver dokumentieren. |
| v5.0.0-10.4.5 | Erneute Verwendung eines Refresh-Tokens durch öffentliche Clients begrenzen | Entfällt | Vertraulicher Portal-Client mit Code Flow und PKCE, Offline Access deaktiviert. Kein öffentlicher Refresh-Client in EG-AA. |

## V11 bis V15 · Kryptografie, Transport, Betrieb und Datenschutz

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-11.3.1 | Schwache Verschlüsselungsmodi und Padding vermeiden | Offen | Kryptografische Schutzmechanismen der Zielumgebung mit INFRA erfassen. Die Token-Signatur wird separat unter V9 bewertet. |
| v5.0.0-11.3.2 | Nur zugelassene Verschlüsselungsverfahren und Modi einsetzen | Offen | Wirksame TLS- und gegebenenfalls Speicherverschlüsselung für die FH-Bereitstellung als Konfigurationsnachweis erfassen. |
| v5.0.0-11.4.1 | Zugelassene Hashfunktionen für Sicherheitszwecke verwenden | Teil | RS256 verwendet SHA-256. UUIDv5 dient einer reproduzierbaren fachlichen ID und trägt keine Authentifizierung. Kryptografische Verwendungen in Bibliotheken und FH-Konfiguration abgleichen. |
| v5.0.0-12.1.1 | Unterstützte TLS-Versionen der Zielumgebung prüfen | Offen | TLS-Mindestversion und bevorzugte Version am FH-Ingress ermitteln. Die lokale HTTP-Verbindung ist an Loopback gebunden. |
| v5.0.0-12.2.1 | Externe HTTP-Schnittstellen durchgängig über TLS anbinden | Teil | EG-AA verlangt für Partner außerhalb der lokalen Simulation HTTPS. Tatsächliche FH-Anbindung und alle OctoMesh-Ziele in der Betriebskonfiguration prüfen. |
| v5.0.0-12.2.2 | Vertrauenswürdige Zertifikate am externen Endpunkt verwenden | Teil | HTTPS-Abrufe an beiden Hosts mit Zertifikatsprüfung erfolgreich. Externe Partnerziele stehen aus. |
| v5.0.0-13.4.1 | Versionsverwaltungsdaten aus der Bereitstellung ausschließen | Teil | Dockerfile übernimmt Backend- und Frontend-Dateien gezielt. Der Build-Kontext schließt `.git` aus. Das tatsächlich veröffentlichte Image prüfen. [Dockerfile](../backend/Dockerfile) · [Build-Kontext](../.dockerignore) |
| v5.0.0-14.2.1 | Vertrauliche Werte in Header oder Body übertragen | Teil | Schlüssel und Tokens stehen in Headern. Kundenverlauf und Messreihen-Einzelabrufe übertragen die Kennungen im JSON-Body. Im lokalen Browser und Zugriffslog erscheinen die Kennungen nicht in den neuen Aufrufpfaden. FH-Ingress und Dash0 auf sensible Inhalte in Headern, Bodys und historischen Aufrufpfaden prüfen. [Einzelabrufe](schnittstellen.md#einzelabrufe-mit-json) |
| v5.0.0-14.3.1 | Vertrauliche Daten beim Sitzungsende aus dem Browser entfernen | Offen | Der Rollenwechsel lädt die lokale Oberfläche neu. Für den FH-Login müssen Sitzungsende, DOM, Browsercache und Rücknavigation separat nachgewiesen werden. |
| v5.0.0-15.1.1 | Fristen für Sicherheitsupdates dokumentieren | Offen | Verantwortliche und nach Risiko gestaffelte Fristen für Pakete, Abhängigkeiten und Basisimages festhalten. |
| v5.0.0-15.2.1 | Abhängigkeiten innerhalb dieser Fristen halten | Offen | Für den verwendeten Stand ein Inventar direkter und indirekter Pakete sowie Images vorlegen. Abgleich gegen die vereinbarten Fristen dokumentieren. |
| v5.0.0-15.3.1 | Nur erforderliche Antwortfelder liefern | Teil | AIT-Aggregate sind typisiert und liefern keine Kundendaten. Dashboard, technische Endpunkte und Health-Antworten auf notwendige Felder je Rolle prüfen. [AIT-Tests](../backend/test_ait_tagessummen.py) |

V16 und V17 enthalten in Version 5.0.0 keine Level-1-Anforderungen. Protokollierung und Fehlerverhalten bleiben aus dem STRIDE-Modell eigenständige Arbeitsaufgaben. [STRIDE-Modell](sicherheit.md#stride-bedrohungsmodell-v1)

## Nächste Prüfungen

1. **Mit INFRA und Security-Board.** Zielwerte für Login, Rollen, Sitzung, Logout, HTTPS, Header und Protokollierung abstimmen. Die Zugriffsmatrix anschließend mit den vorgesehenen FH-Identitäten in der Zielumgebung prüfen.
2. **Für die Abgabe.** Die Befunde zu Abhängigkeiten, zur Datenminimierung und zu delegierten Kontrollen mit Zuständigkeit, Prüfdatum und Nachweis aktualisieren. Bei neuen Funktionen die Anwendbarkeit erneut prüfen.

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

Die Matrix dokumentiert einzelne Nachweise und offene Kontrollen. Sie ist keine Zertifizierung. [Aktueller Prüflauf und Grenzen](#prüfprotokoll-vom-27122026) · [Diensttoken ohne Empfängerbindung](sicherheit.md#dienstidentitäten)

**70 Kontrollen** · 40 Belegt · 4 Delegiert · 10 Entfällt · 16 Teil

## V1 und V2 · Ausgabe, Validierung und Fachlogik

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-1.2.1 | Ausgabe passend zum HTML-, HTTP- oder JSON-Kontext behandeln | Belegt | Fachwerte als Textknoten, feste SVG-Attributnamen und numerische Koordinaten. Logout-HTML verwendet escape, Redirects kodieren Parameter. API-Antworten werden serialisiert. |
| v5.0.0-1.2.2 | Dynamische URLs sicher zusammensetzen | Belegt | Dashboard mit URLSearchParams und encodeURIComponent, Loginziel aus festen Origins. HTTPS-Prüfung für OctoMesh und Partner, Testausnahme nur Loopback. [URL-Tests](../backend/test_http_schutz.py) |
| v5.0.0-1.2.3 | JSON und dynamisches JavaScript strukturiert ausgeben | Belegt | Dashboard-Skripte stammen aus einer festen HTML-Datei. Responses verwenden FastAPI-Serialisierung oder für den Tagesstream `json.dumps`. Das Dashboard liest Daten über Fetch. |
| v5.0.0-1.2.4 | SQL und GraphQL mit gebundenen Datenparametern verwenden | Belegt | 59 SQL-Aufrufstellen geprüft. Gebundene Werte und feste SQL-Fragmente. GraphQL mit festen Dokumenten und Variablen. Siehe Prüfprotokoll unten. |
| v5.0.0-1.2.5 | Eingaben vom Shell-Aufruf trennen | Entfällt | Webanfragen lösen keine Betriebssystembefehle aus. Betriebs- und Restore-Skripte werden separat aufgerufen. |
| v5.0.0-1.3.1 | Eingeliefertes HTML für Rich Text bereinigen | Entfällt | EG-AA bietet keine Rich-Text-Eingabe und rendert Fachwerte als Text. |
| v5.0.0-1.3.2 | Dynamische Codeausführung vermeiden | Belegt | Anwendungscode und Dashboard wurden auf dynamische Codeauswertung geprüft. Stammdaten und Partnerantworten werden als Daten ausgewertet. |
| v5.0.0-1.5.1 | XML-Parser restriktiv konfigurieren | Entfällt | Keine XML-Eingabe oder XML-Verarbeitung in den geprüften Anwendungspfaden. Das Dashboard erzeugt seine SVG-Elemente im DOM. |
| v5.0.0-2.1.1 | Eingaberegeln dokumentieren | Belegt | [Eingaberegeln](#eingaberegeln) und [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) definieren die fachlichen und sicherheitsrelevanten Felder. |
| v5.0.0-2.2.1 | Sicherheits- und fachrelevante Eingaben validieren | Teil | Konto, Zeiträume und Marktstatus werden serverseitig geprüft. Grenzwerte aller Datumsberechnungen und echte Partnerantworten sind nicht vollständig geprüft. |
| v5.0.0-2.2.2 | Validierung im Backend durchsetzen | Belegt | Die vorhandenen FastAPI-Routen und Partnerclient-Tests prüfen die relevanten Eingaben am Server. [Dashboard-Tests](../backend/test_dashboard.py) · [Partner-Tests](../backend/test_partner.py) |
| v5.0.0-2.3.1 | Fachschritte in der vorgesehenen Reihenfolge ausführen | Teil | Passwortwechsel verlangt Sitzung, aktuelles und bestätigtes neues Passwort. Reihenfolge von Prognose und Testposition lokal geprüft. Persönliche Zuordnung im gemeinsamen Marktlauf offen. |

## V3 bis V5 · Browser, HTTP und Dateien

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-3.2.1 | Auslieferung im vorgesehenen Browserkontext prüfen | Belegt | Backend setzt nosniff. JSON und NDJSON erhalten CSP sandbox und default-src 'none'. Dashboard verbietet Einbettung. [HTTP-Tests](../backend/test_http_schutz.py) |
| v5.0.0-3.2.2 | Fremde Inhalte als Text ausgeben | Belegt | Dashboard verwendet `textContent`, Textknoten und DOM-APIs für dynamische Werte. [Dashboard-Quellcode](../frontend/index.html) |
| v5.0.0-3.3.1 | Sichere Cookie-Attribute und Namenspräfix | Belegt | FH-Modus verwendet Secure, HttpOnly, SameSite=Lax, Path=/ und __Host- ohne Domain. Login und erneute Anmeldung im [HTTPS-Testclient](../backend/test_portal_oidc.py). Lokaler HTTP-Modus ausgenommen. |
| v5.0.0-3.4.1 | HSTS für den HTTPS-Browserzugang | Teil | Portal, Sitzungsstatus und Health lieferten HSTS mit max-age=31536000 und includeSubDomains. Vollständige Abdeckung aller Ingress-Antworten durch INFRA bestätigen. |
| v5.0.0-3.4.2 | CORS-Freigaben auf erlaubte Ursprünge begrenzen | Entfällt | Dashboard und Daten-API verwenden denselben Ursprung. Die Anwendung setzt lokal keine CORS-Freigaben. Bei FH-Ingress und Login-Konfiguration erneut abgleichen. |
| v5.0.0-3.5.1 | Zustandsändernde Browseraufrufe absichern | Belegt | Zustandsänderungen im Dashboard verlangen einen eigenen Aktionsheader, Konten zusätzlich gleichen Origin. Logout prüft Origin. OIDC-Callback ist an den einmaligen Loginvorgang mit state und PKCE gebunden. |
| v5.0.0-3.5.2 | Preflight-Schutz bei darauf gestützter Architektur prüfen | Entfällt | Es gibt derzeit keine CORS-Freigabe als Zugangsmodell. Falls die FH-Anbindung Preflight als Sicherheitskontrolle nutzt, neu bewerten. |
| v5.0.0-3.5.3 | Schreibaktionen über ändernde HTTP-Methoden ausführen | Belegt | Konten, Passwort, Logout, Nachimport und Testmarkt schreiben über POST. Prognose-GET liest den Status. OIDC-Redirects prüfen den gestarteten Loginvorgang. |
| v5.0.0-4.1.1 | Passende Medientypen und Zeichencodierung liefern | Teil | HTML mit UTF-8, JSON und NDJSON einschließlich ausgewählter Fehlerpfade geprüft. Antworten des vorgeschalteten Ingress bei Fehlern bleiben separat zu prüfen. |
| v5.0.0-4.4.1 | WebSockets über TLS betreiben | Entfällt | EG-AA verwendet HTTP und einen NDJSON-Stream für die Zeitraumprüfung. Es gibt keine WebSocket-Verbindung. |
| v5.0.0-5.2.1 | Dateiupload-Größe begrenzen | Entfällt | EG-AA nimmt keine Dateiuploads über die Anwendung an. |
| v5.0.0-5.2.2 | Endung und Inhalt hochgeladener Dateien abgleichen | Entfällt | EG-AA nimmt keine Dateien über einen Upload-Endpunkt an. |
| v5.0.0-5.3.1 | Hochgeladene oder erzeugte öffentliche Dateien von der Ausführung ausschließen | Entfällt | Es gibt keinen durch Webeingaben befüllten öffentlichen Dateispeicher. |
| v5.0.0-5.3.2 | Dateipfade aus vertrauenswürdigen Angaben bilden | Belegt | Dashboard-Dateipfad ist fest vorgegeben. Die Mitgliedszuordnungsdatei kommt aus serverseitiger Konfiguration. Eine Benutzer-ID wird erst nach dem Lesen als Schlüssel in der Zuordnung verwendet. [Authentifizierung](../backend/auth.py) |

## V6 und V7 · Anmeldung und Sitzungen

Prüfumfang vom 27.12.2026 für [EG-AA-Kundenkonten](sicherheit.md#eg-aa-kundenkonten). Die Passwortregeln für persönliche FH-Identitäten bleiben beim Identitätsdienst. [Tests im lokalen und im FH-Modus](../backend/test_kundenverwaltung.py).

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-6.1.1 | Schutz der Anmeldung und Umgang mit Fehlversuchen dokumentieren | Belegt | [Fehlversuche](#fehlversuche) dokumentieren Zeitfenster, Rücksetzung und Grenzen der prozesslokalen Sperre. |
| v5.0.0-6.2.1 | Mindestlänge für selbst gesetzte Passwörter | Belegt | Backend verlangt 15 bis 128 Zeichen. Ein zu kurzes Passwort wird mit 400 abgelehnt. |
| v5.0.0-6.2.2 | Passwortänderung ermöglichen | Belegt | Freiwilliger Wechsel im Test mit temporärer Tabelle. Das neue Passwort funktioniert, das alte wird abgelehnt. |
| v5.0.0-6.2.3 | Aktuelles Passwort bei der Änderung prüfen | Belegt | Aktives Kundenkonto, bisheriges und bestätigtes neues Passwort erforderlich. Falsches bisheriges Passwort ergibt 401. |
| v5.0.0-6.2.4 | Häufig genutzte Passwörter abweisen | Belegt | [9.728 lokale Vergleichswerte](sicherheit.md#eg-aa-kundenkonten), Abweisung beim Wechsel und erneute Generierung bei Treffern getestet. |
| v5.0.0-6.2.5 | Zeichenwahl ohne erzwungene Zeichengruppen | Belegt | Keine vorgeschriebenen Zeichenklassen. Leere Eingaben, reine Wiederholungen und häufige Passwörter werden als zu einfach abgewiesen. |
| v5.0.0-6.2.6 | Passwortfeld beim Eingeben maskieren | Belegt | Login, aktuelles Passwort und beide Felder des neuen Passworts verwenden type=password. [Formulartest](../backend/test_http_schutz.py) |
| v5.0.0-6.2.7 | Einfügen und Passwortmanager unterstützen | Belegt | Autocomplete current-password bzw. new-password, kein Paste-Verbot. Quellprüfung und Formulartest belegen die erlaubte Nutzung. Keine Produktzertifizierung einzelner Passwortmanager. |
| v5.0.0-6.2.8 | Passwort unverändert prüfen | Belegt | Der Server prüft die vollständigen UTF-8-Bytes mit scrypt. Die Längengrenze weist überlange Eingaben zurück. Der Leerraumtest verändert das gespeicherte Passwort nicht. |
| v5.0.0-6.3.1 | Schutz gegen wiederholte fehlgeschlagene Anmeldungen durchsetzen | Belegt | Kundenlogin und Wechsel verwenden dieselbe Begrenzung. Tests für fünf Fehlversuche je Konto, 30 insgesamt, HTTP 429 und Freigabe nach 60 Sekunden. Gilt je Prozess. |
| v5.0.0-6.3.2 | Standardkonten ausschließen | Belegt | Keine Standardkonten im App-Schema. Individuelle Konten durch OIDC-Admin. Demo- und Testmodus im FH-Manifest deaktiviert. |
| v5.0.0-6.4.1 | Initialpasswörter oder Aktivierungscodes absichern | Teil | Zufällige Startpasswörter bleiben wie vereinbart fünf Monate nutzbar. Die kurze Frist oder der Einmalgebrauch nach ASVS ist nicht belegt. |
| v5.0.0-6.4.2 | Auf Passworthinweise und Sicherheitsfragen verzichten | Belegt | Die Hilfe verweist an die Administration. Weder Passworttipps noch Sicherheitsfragen sind in den Formularen oder der Konten-API vorgesehen. |
| v5.0.0-7.2.1 | Sitzungs- und Benutzertokens vertrauenswürdig prüfen | Belegt | FastAPI prüft OIDC-Tokens und lokale Rollenzuordnung serverseitig. [Signierte Testtokens](../backend/test_oidc_api.py) · [Dashboard-Tests](../backend/test_dashboard.py) |
| v5.0.0-7.2.2 | Dynamische Benutzersitzungen verwenden | Belegt | Server hält die Sitzung bis zum ID-Token-Ablauf oder maximal eine Stunde. [Portal](../backend/portal_oidc.py) |
| v5.0.0-7.2.3 | Sitzungsreferenzen zufällig und je Sitzung eindeutig erzeugen | Belegt | Das reguläre Portal erzeugt für OIDC- und Kundensitzungen jeweils eine Referenz mit secrets.token_urlsafe(32). Die getrennte lokale Rollendemo gehört nicht zum FH-Betrieb. |
| v5.0.0-7.2.4 | Bei erneuter Anmeldung Sitzung erneuern und frühere beenden | Belegt | [Erneuter HTTPS-Login](../backend/test_portal_oidc.py) ersetzt die Referenz. Die alte Sitzung wird abgewiesen. Kunden müssen sich vor einer erneuten Anmeldung abmelden. Passwortwechsel rotiert die Sitzung. |
| v5.0.0-7.4.1 | Abgelaufene oder beendete Sitzungen abweisen | Belegt | Nach Logout, Ablauf oder Rotation akzeptiert das Backend alte Referenzen nicht mehr. [Kundentests](../backend/test_kunden_lokal.py) und [OIDC-Tests](../backend/test_portal_oidc.py). |
| v5.0.0-7.4.2 | Sitzungen für deaktivierte Konten beenden | Teil | Kontensperre beendet Kundensitzungen. Eine Sperre beim externen Identitätsdienst wird während einer bestehenden OIDC-Sitzung nicht laufend abgefragt. |

[Testprotokoll für Rollen und Sitzungen](m3-testprotokoll.md#rollen-und-sitzungen). V6 bewertet die EG-AA-Konten. Die Aussagen zur Passwortänderung stützen sich auf [Servervalidierung](../backend/kunden_lokal.py) und [PostgreSQL-Test](../backend/test_kundenverwaltung.py). Der FH-Host im TestClient wird lokal simuliert.

## V8 bis V10 · Rechte, Tokens und OAuth

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-8.1.1 | Funktions- und Objektzugriffsregeln dokumentieren | Belegt | Rollen, Objektzuordnung und die Zugriffsvorgaben aller aktuellen HTTP-Routen sind dokumentiert. Das FH-Rollenmapping bleibt Teil der Integrationsprüfung. [Zugriffsmatrix](schnittstellen.md#zugriffsmatrix) |
| v5.0.0-8.2.1 | Funktionen nur explizit berechtigten Rollen freigeben | Teil | 14 Verwaltungsaufrufe als OIDC-Mitglied lokal abgewiesen. Rollentests und Kundenverwaltung belegt. Dienstrollenfreigabe und reale FH-Identitäten offen. |
| v5.0.0-8.2.2 | Zugriff auf einzelne Datenobjekte autorisieren | Teil | Zwei getrennte Kunden, fremde Messreihe und Mandant lokal geprüft. Echte OIDC-Zuordnung und Partnerobjekte noch nicht gemeinsam geprüft. |
| v5.0.0-8.3.1 | Berechtigungen serverseitig durchsetzen | Belegt | Rollen-, Objekt- und Dienstprüfungen liegen im Backend. Lokale Tests prüfen Ablehnungen vor dem Laden geschützter Daten. [Token-Tests](../backend/test_oidc_api.py) · [AIT-Tests](../backend/test_ait_tagessummen.py) |
| v5.0.0-9.1.1 | Integrität selbstenthaltener Tokens prüfen | Belegt | Signatur eines gültigen lokalen RS256-Tokens wird akzeptiert. Eine Signatur mit fremdem Schlüssel wird abgelehnt. [Token-Tests](../backend/test_oidc_api.py) |
| v5.0.0-9.1.2 | Nur fest zugelassene Tokenalgorithmen zulassen | Belegt | Header-Prüfung und Dekodierung erlauben im Backend ausschließlich RS256. [Authentifizierung](../backend/auth.py) |
| v5.0.0-9.1.3 | Token-Schlüssel ausschließlich aus vertrauenswürdigen Quellen laden | Belegt | Die Benutzer-API übernimmt die HTTPS-JWKS-Adresse aus Serverkonfiguration, AIT aus einer Konstanten und das Portal aus hostgeprüfter Discovery. Token geben nur die Schlüsselkennung vor. |
| v5.0.0-9.2.1 | Zeitliche Gültigkeit von Tokens prüfen | Belegt | Abgelaufene und noch nicht gültige Tokens ergeben 401. Lokale Tests für [Portal](../backend/test_portal_oidc.py), [Benutzer-API](../backend/test_oidc_api.py) und [AIT](../backend/test_ait_tagessummen.py) prüfen jeweils `exp` und `nbf`. |
| v5.0.0-10.4.1 | Registrierte Redirect-URIs exakt abgleichen | Delegiert | Registrierte URI und Vergleichsregel beim FH-Autorisierungsserver bestätigen. |
| v5.0.0-10.4.2 | Autorisierungscode einmalig verwenden | Delegiert | Einmalgebrauch und Widerrufsverhalten bei OctoMesh bestätigen. |
| v5.0.0-10.4.3 | Autorisierungscode kurz gültig halten | Delegiert | Für den Portal-Code-Flow die konfigurierte Gültigkeitsdauer bestätigen. |
| v5.0.0-10.4.4 | Pro Client nur benötigte OAuth-Grants erlauben | Delegiert | Erlaubte Grants für die getrennten Benutzer- und Dienstclients beim Autorisierungsserver dokumentieren. |
| v5.0.0-10.4.5 | Erneute Verwendung eines Refresh-Tokens durch öffentliche Clients begrenzen | Entfällt | Vertraulicher Portal-Client mit Code Flow und PKCE, Offline Access deaktiviert. Kein öffentlicher Refresh-Client in EG-AA. |

## V11 bis V15 · Kryptografie, Transport, Betrieb und Datenschutz

| ASVS-ID | Prüfaspekt für EG-AA | Status | Nachweis oder nächster Prüfschritt |
|---|---|---|---|
| v5.0.0-11.3.1 | Schwache Verschlüsselungsmodi und Padding vermeiden | Teil | Kein eigener Verschlüsselungsmodus im Anwendungscode. Beide beobachteten TLS-Verbindungen verwendeten AES-GCM. Vollständige Ingress-Konfiguration fehlt. |
| v5.0.0-11.3.2 | Nur zugelassene Verschlüsselungsverfahren und Modi einsetzen | Teil | TLS 1.3 mit TLS_AES_256_GCM_SHA384 auf beiden öffentlichen Hosts beobachtet. Zulässige Gesamtliste bei INFRA offen. |
| v5.0.0-11.4.1 | Zugelassene Hashfunktionen für Sicherheitszwecke verwenden | Belegt | SHA-256 für PKCE, RS256 und Listenvergleich, scrypt für Passwörter. UUIDv5 dient nur fachlichen IDs. Bewertung betrifft den EG-AA-Code. |
| v5.0.0-12.1.1 | Unterstützte TLS-Versionen der Zielumgebung prüfen | Teil | Beide Hosts handelten TLS 1.3 aus. Mindestversion und alle erlaubten Protokolle nur mit der Ingress-Konfiguration nachweisbar. |
| v5.0.0-12.2.1 | Externe HTTP-Schnittstellen durchgängig über TLS anbinden | Teil | OctoMesh und Partner prüfen HTTPS außerhalb lokaler Testpfade. FH-Hosts mit HTTPS geprüft. Gemeinsame Partnerziele stehen aus. |
| v5.0.0-12.2.2 | Vertrauenswürdige Zertifikate am externen Endpunkt verwenden | Belegt | Beide aktiven EG-AA-Hosts mit regulärer Zertifikatsprüfung und Hostnamenvergleich erfolgreich aufgerufen. Neue Partnerziele bei Freigabe separat prüfen. |
| v5.0.0-13.4.1 | Versionsverwaltungsdaten aus der Bereitstellung ausschließen | Belegt | Isolierte Prüfung der Projekt-Images unter /app ohne .git oder .svn. Docker-Kontext und explizite COPY-Regeln schließen Repository-Metadaten aus. |
| v5.0.0-14.2.1 | Vertrauliche Werte in Header oder Body übertragen | Teil | Fachkennungen im JSON-Body, Token in Headern oder im Logout-Formular. OIDC-Code im Callback-Query mit Logfilter. Vollständige Telemetrie-Redaktion offen. |
| v5.0.0-14.3.1 | Vertrauliche Daten beim Sitzungsende aus dem Browser entfernen | Teil | Portal leert die Ansicht bei Logout, Seitenwechsel und Ablauf. Lokaler Chrome-Test mit zwei Tabs und unterbundener Formularnavigation. Eine externe Kontensperre entfernt bereits sichtbare Daten nicht unmittelbar. |
| v5.0.0-15.1.1 | Fristen für Sicherheitsupdates dokumentieren | Belegt | [Risikobasierte Wartungsfristen](#wartung) für Projektabhängigkeiten und Basisimages dokumentiert. Interne Festlegung für EG-AA. |
| v5.0.0-15.2.1 | Abhängigkeiten innerhalb dieser Fristen halten | Teil | Python-Inventar für zwei Images und pip check liegen vor. Historische Fristeinhaltung sowie vollständige Prüfung der Betriebssystempakete fehlen. |
| v5.0.0-15.3.1 | Nur erforderliche Antwortfelder liefern | Teil | Health und Readiness liefern nur Status oder allgemeine Fehlermeldungen. Kontoausgabe und AIT-Felder getestet. Abschließende Feldprüfung aller Fachantworten offen. |

V16 und V17 enthalten in Version 5.0.0 keine Level-1-Anforderungen. Protokollierung und Fehlerverhalten bleiben aus dem STRIDE-Modell eigenständige Arbeitsaufgaben. [STRIDE-Modell](sicherheit.md#stride-bedrohungsmodell-v1)

## Prüfprotokoll vom 27.12.2026

Geprüft wurden die 33 zuvor teilweise belegten und sechs offenen Punkte anhand der oben verlinkten OWASP-CSV v5.0.0. 23 erhielten einen Nachweis im beschriebenen Umfang. 16 bleiben teilweise belegt. Die vier an OctoMesh delegierten Kontrollen bleiben davon getrennt. Das ist eine interne Bewertung.

- **WSL** · 259 Tests bestanden, eine Starlette/AnyIO-DeprecationWarning. Befehl und isolierte PostgreSQL-Optionen wie im [ersten Prüflauf](m3-testprotokoll.md#rollen-und-sitzungen). [HTTP-Schutz](../backend/test_http_schutz.py) und [OIDC-Rollen](../backend/test_portal_oidc.py) ergänzen die bisherigen Tests.
- **Funktionstest** · Lokaler FastAPI-Testclient mit Loopback-Entwicklungsmodus, echten OctoMesh-Daten und schreibgeschützter lokaler PostgreSQL-Verbindung. Health, Readiness, Dashboard, Importstatus, Nettoverlauf, Übersicht und Grundabrechnung lieferten 200. Der 24.10.2026 ergab −476,265 kWh netto und 21 Kundenzeilen.
- **Chrome** · Lokale Oberfläche mit simulierten Mitgliedssitzungen. POST-Abmeldung, Bereinigung eines zweiten Tabs, simuliertes Zeitende und Rückkehr zur Anmeldung geprüft. Bei unterbundener Formularnavigation war die Identität bereits aus dem DOM entfernt. Bei Netzverlust kann der Server die Abmeldung erst verarbeiten, wenn ihn eine Anfrage erreicht.
- **FH** · HTTPS-GET mit Zertifikatsprüfung für Portal und Health. TLS 1.3, AES-256-GCM und HSTS mit einem Jahr Laufzeit beobachtet. Keine Aussage über alle zulässigen Verfahren. Die Rollenprüfungen liefen lokal.
- **Datenzugriff** · AST-Auswertung der Backend-Module ohne Testdateien ergab 35 direkte SQL-Literale, 22 Verweise auf festgelegte Abfragen und zwei Einbettungen der festen Abfrage NEUESTE_MESSWERTE. Eingaben werden als Parameter gebunden. Die vier GraphQL-Übergabestellen in main, grundabrechnung und octomesh_client verwenden feste Dokumente, für dynamische Werte Variablen.

### Eingaberegeln

| Bereich | Serverseitige Regeln |
|---|---|
| Konten | Kundennummer mit 1–20 ASCII-Ziffern. Aktionen anlegen, sperren, freigeben oder passwort. Persönlicher Admin und eindeutige OctoMesh-Zuordnung. Zusätzliche Kontofelder unzulässig. |
| Passwort | Aktuelles Passwort mit 1–128 Zeichen, neues mit 15–128 Zeichen, Bestätigung identisch. Sperrliste und bisheriges Passwort prüfen. |
| Tagesdaten | ISO-Kalendertage in Europe/Vienna. Technische Tagessummen maximal 31 Tage einschließlich beider Grenzen. Kundenansicht nur Datum und optional Monat oder Jahr als Zeitraum. Kundenzuordnung aus Sitzung. |
| Historie | Nettoverlauf mit 30, 90, 365 Tagen oder allen Tagen. Messreihenkennung nicht leer. Kundenverlauf mit 1–128 Zeichen langer Kennung im JSON-Body. |
| Partner | AIT-Historie bis zu 731 Tage, bei Prognose höchstens D−2. Prognose nach Auftrags-ID, EG und Tag abgleichen. Position nur im lokalen Testmodus nach fertigem Ergebnis und für offenen Markt. [Verträge](schnittstellen.md) |

### Fehlversuche

Login und Wechsel zählen pro Prozess innerhalb der letzten 60 Sekunden höchstens fünf offene oder fehlgeschlagene Versuche je Nummer und 30 insgesamt. Weitere Anfragen erhalten 429. Erfolg entfernt die Versuche der Nummer. Nach Ablauf wird der Zähler automatisch freigegeben. Fehlversuche setzen keine dauerhafte Kontosperre. Wiederholte Last kann die Anmeldung zeitweilig auch für andere Kunden beeinträchtigen. Neustarts löschen die Zähler. Bei mehreren Replikaten wäre eine gemeinsame Begrenzung erforderlich.

### Wartung

Interne Arbeitsregel ab 27.12.2026 für Gruppe AA, keine Terminvorgabe der FH. Bei jedem Release und mindestens monatlich direkte und indirekte Bibliotheken sowie Basisimages prüfen. Ab Bekanntwerden eines relevanten Herstellerhinweises gelten für Behebung oder dokumentierte Eindämmung folgende Zielzeiten.

| Risiko | Frist |
|---|---|
| Kritisch oder aktiv ausgenutzt | 24 Stunden |
| Hoch | 7 Tage |
| Mittel | 30 Tage |
| Niedrig und reguläre Aktualisierungen | 90 Tage |

Betroffene Version, Verantwortliche, Datum, Maßnahme und Test im Projektprotokoll erfassen. Bei ausstehender Herstellerkorrektur den verbleibenden Schutz und nächsten Prüftermin festhalten. Plattformkomponenten mit INFRA koordinieren.

**Inventar der Python-Pakete** · Backend `fh-portal-schutz-20261227` und Importer `fh-liefertage-e343014fab` gemäß [Image-Digests](../deploy/fh/kustomization.yaml). Beide Images isoliert ohne Netzwerk geprüft. `pip check` meldete konsistente Abhängigkeiten. Das prüft keine Sicherheitsmeldungen.

```text
annotated-types 0.8.0, anyio 4.16.0, certifi 2026.11.20, cffi 2.1.1
click 8.5.1, cryptography 51.0.0, fastapi 0.115.12, h11 0.16.0
httpcore 1.0.9, httpx 0.28.1, idna 3.20, pip 25.0.1
psycopg 3.3.9, psycopg-binary 3.3.9, pycparser 3.12
pydantic 2.14.4, pydantic_core 2.50.5, PyJWT 2.15.1
python-dotenv 1.2.4, starlette 0.46.2, typing_extensions 4.16.0
typing-inspection 0.4.5, tzdata 2026.6, uvicorn 0.34.2
```

## Nächste Prüfungen

1. **Mit INFRA und Security-Board.** Zielwerte für Login, Rollen, Sitzung, Logout, HTTPS, Header und Protokollierung abstimmen. Die Zugriffsmatrix anschließend mit den vorgesehenen FH-Identitäten in der Zielumgebung prüfen.
2. **Für die Abgabe.** Die Befunde zu Abhängigkeiten, zur Datenminimierung und zu delegierten Kontrollen mit Zuständigkeit, Prüfdatum und Nachweis aktualisieren. Bei neuen Funktionen die Anwendbarkeit erneut prüfen.

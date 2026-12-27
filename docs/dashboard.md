# EG-AA-Dashboard

[Start](../README.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md) · [Projektstand](projektstand.md)

Im [FH-Portal](https://eg-aa-portal.machasing.com/dashboard) und [lokal](http://localhost:8000/dashboard) **Mit OctoMesh anmelden** wählen. Das persönliche Konto bestimmt die Ansicht. `EnergyCommunityManagement` öffnet die Adminbereiche dieses Rundgangs. `EnergyCommunityReporting` öffnet **Meine Messreihen**. Die Liste bleibt ohne Zuordnung leer. In FH fehlt die Mitgliederdatei noch. **Abmelden** beendet die Sitzung. [Berechtigungen](schnittstellen.md#benutzer-und-dienstzugriffe)

Unter [Kundenverwaltung](betrieb.md#kundenverwaltung-im-dashboard) richten persönlich angemeldete Admins Zugänge für vorhandene OctoMesh-Kunden ein. Im Bereich **Als Kunde anmelden** die Kundennummer und das Passwort der jeweiligen Umgebung eingeben. [FH-Selbsttest](fh-deployment.md#kundenkonto-in-fh-testen). Neue Startpasswörter gelten fünf Monate. Nach Ablauf ist ein Reset durch einen Admin nötig. [Selbst gewählte Passwörter](betrieb.md#persönliches-kundenpasswort) laufen nicht ab.

Unter **Energie und Abrechnung** ein Datum wählen. **Tag** öffnet die einzelnen Messwerte aus OctoMesh. **Monat** zeigt den Kalendermonat mit einer Zeile pro Tag, **Jahr** das Kalenderjahr mit einer Zeile pro Monat. Zum Testen mit Konto 1002 den 10.12.2026 wählen und den Tageswert mit dem 10. Dezember in der Monatsansicht vergleichen. Der Dezemberwert in der Jahresansicht entspricht der Monatsübersicht.

**Meine Abrechnungsvorschau** verwendet die gespeicherten PostgreSQL-Tagessummen bis zum letzten laut Importplan abgeschlossenen Liefertag. Laufende Zeiträume tragen einen Stichtag. OctoMesh liefert die aktuelle Zuordnung, die Teilnahmezeiträume und die aktuellen Demotarife. Die Vorschau addiert die täglich auf Cent gerundeten Kosten für EG-Bezug und die Gutschriften für verteilte Erzeugung. Überwiegt die Gutschrift, erscheint ein Guthaben. Die Beträge sind vorläufig. Historische Tarifgültigkeit und Marktgeschäfte sind darin nicht berücksichtigt.

Tage ohne Teilnahme zählen nicht mit. Fehlende Register, unpassende Messreihen oder eine unvollständige Anzahl abrechenbarer Intervalle lassen die betroffene Summe offen. Sind EG-Mengen oder dafür benötigte Preise unvollständig, bleibt auch der Saldo offen.

**Meine Anlagen und Zählpunkte** gruppiert die eigenen Verbraucher und Erzeuger nach Anlage. Angezeigt werden Nummer, Status, Datenquelle und, soweit hinterlegt, erste Teilnahme und Teilnahmefaktor. Die Zuordnung stammt aus der angemeldeten Sitzung und den aktuellen OctoMesh-Stammdaten. Auch an Tagen vor der Teilnahme bleiben die zugeordneten Anlagen sichtbar. Ein Strich steht für einen nicht verfügbaren Wert.

**Mein Tagesverlauf** zeigt Verbrauch und Erzeugung je Viertelstunde in Wiener Zeit. Wähle **Alle eigenen Zählpunkte** oder einen einzelnen Zählpunkt mit Teilnahme am Liefertag. Wechsle zwischen **Gesamt** und **Nur EG-Anteil**. Der EG-Anteil umfasst den Bezug aus der Gemeinschaft und die darin verteilte Erzeugung. Für die verteilte Erzeugung wird der Überschuss abgezogen.

Unter **Viertelstunden als Tabelle** stehen die Werte mit bis zu sechs Nachkommastellen. Die Tageskarten runden auf drei Stellen. Der Intervallbeginn wird bei der Zeitumstellung im Herbst mit UTC-Offset ergänzt. Je Tag gibt es 92, 96 oder 100 Intervalle. Fehlt bei einem teilnehmenden Zählpunkt ein benötigter Wert oder ist die Qualität nicht L1 oder L2, bleibt die betroffene Kurve an dieser Stelle offen. Außerhalb der Teilnahme erscheint ebenfalls ein Strich. Echte Nullwerte werden als 0,000 kWh angezeigt.

**Meine Tarife** zeigt die aktuellen EG-Demotarife für Bezug und verteilte Erzeugung. Die Euro-Vorschau verwendet nur die jeweilige EG-Menge und dieselbe Berechnung wie die Grundabrechnung. Bei fehlendem Tarif oder unvollständiger Messreihe bleibt der betreffende Betrag offen. Die Vorschau belegt keine historische Tarifgültigkeit.

Die Screenshots zeigen den lokalen Stand vom 05.12.2026. Die Texte beschreiben auch die später ergänzte Anzeige der Teilnahme und fehlender Werte. Sie zeigen Messdaten aus der Laborumgebung sowie den lokalen Testmarkt. Kunden-, Zählpunkt- und Positionskennungen sind in den Bildern anonymisiert.

## Inhaltsverzeichnis

- [Lokale Rollen-Demo](#lokale-rollen-demo)
- [Übersicht](#übersicht)
- [Tagesbilanz](#tagesbilanz)
- [Energieprofile](#energieprofile)
- [Datenqualität](#datenqualität)
- [Zählpunkte](#zählpunkte)
- [Grundabrechnung](#grundabrechnung)
- [Prognose und Handel](#prognose-und-handel)

## Lokale Rollen-Demo

Nur beim lokalen Entwicklungsstart ohne OIDC-Konfiguration öffnet **Admin** die vollständige Betreiberansicht. **Mitglied-Demo** öffnet **Meine Messreihen** mit der Viertelstundenprüfung für einen fest zugeordneten Demo-Haushalt. Beim Start ist der Testtag **23.10.2026** ausgewählt. Über **Messreihen prüfen** lässt sich auch ein anderer Liefertag prüfen.

Die lokale Rollenwahl gilt pro Browser-Sitzung. Das Backend verweigert dem Demo-Mitglied sowohl die Gesamtsicht als auch eine Messreihe außerhalb seines Zählpunkts. Der lokale Eintrag `EG_DASHBOARD_DEMO_ZAEHLPUNKT` in `.env` enthält die OctoMesh-Zählpunkt-ID des Demo-Haushalts. Der FH-Demozugang wurde entfernt. [Lokales Dashboard starten](betrieb.md#lokal-starten) · [Benutzer- und Dienstzugriffe](schnittstellen.md#benutzer-und-dienstzugriffe)

## Übersicht

Für den gewählten Liefertag sind Nettoenergie, Zählpunkte und vollständige Messreihen direkt sichtbar. Darunter folgen Datenstand, letzter Import und der Nettoverlauf der letzten 30 gespeicherten Tage.

![Übersicht mit Liefertag, Datenqualität und 30-Tage-Nettoverlauf](screenshots/01-uebersicht.png)

## Tagesbilanz

**Einzelner Tag** zeigt die Nettoenergie und teilt den Verbrauch in gedeckte und ungedeckte Energie auf. Der Deckungsanteil ist als Balken sichtbar.

![Tagesbilanz mit Nettoenergie und Aufteilung des Verbrauchs](screenshots/02-tagesbilanz.png)

Mit **30 Tage**, **90 Tage**, **365 Tage** und **Alle Daten** lässt sich der gespeicherte Nettoverlauf bis zu einem gewählten Liefertag prüfen. Einzelwerte stehen unter **Tageswerte als Tabelle**.

![Tagesbilanz mit einem vollständigen 365-Tage-Nettoverlauf](screenshots/03-tagesbilanz-zeitraum.png)

## Energieprofile

Im **Monatsverlauf** vergleicht das obere Diagramm Verbrauch, Erzeugung und EG-Deckung je Monat. Darunter stehen Deckungsgrad und Überschussquote als Monatsverläufe und als Gesamtauswertung für den gewählten Zeitraum.

![Monatliche Energieprofile mit Balkendiagramm und Quotenverläufen](screenshots/04-energieprofile.png)

Das **Tagesprofil** öffnet den neuesten Liefertag mit gespeicherten Viertelstundenwerten. Wähle im Datumsfeld einen anderen Liefertag und klicke **Profil laden**. Das Diagramm zeigt Verbrauch und Erzeugung (G.01), EG-Deckung (G.03) und Überschuss (P.01T) in kWh je Viertelstunde. Unter **Viertelstunden als Tabelle** stehen die Einzelwerte mit Beginn in Wiener Zeit. In der wiederholten Herbststunde unterscheidet der UTC-Offset die Intervalle. [Viertelstundenimport](betrieb.md#viertelstunden-für-einen-liefertag-speichern)

Sind für den gewählten Tag vollständige Tagessummen vorhanden, lädt **Profil laden** fehlende Viertelstundenwerte aus OctoMesh nach, gleicht sie mit den Tagessummen ab und speichert sie in PostgreSQL. Weitere Aufrufe verwenden die gespeicherten Werte.

Über dem Energiediagramm zeigt eine goldene Kurve den ungefähren Sonnenstand für Salzburg bei freiem Horizont. Beide Diagramme nutzen dieselbe Zeitachse. Hellgelbe Flächen markieren den Tag und hellviolette die Nacht. Die angezeigten Auf- und Untergangszeiten werden aus dem gewählten Datum berechnet. [NOAA-Sonnenstandsberechnung](https://gml.noaa.gov/grad/solcalc/solareqns.PDF)

Für den lokalen Vergleich sind der **21.06.2026** (Sommer), der **21.12.2025** (Winter) und der **23.10.2026** (Pilotimport) verfügbar. Der Sommertag hat einen deutlich längeren Sonnenbogen und im OctoMesh-Datensatz knapp die doppelte Stromerzeugung des Wintertags.

![Tagesprofil mit Viertelstundenwerten und berechneten Tag- und Nachtphasen](screenshots/10-tagesprofil.png)

## Datenqualität

Die Einzeltagsprüfung zeigt vollständige und auffällige Messreihen, die für den gewählten Tag erwartet werden. **Datenqualität von–bis** prüft direkt in OctoMesh, ob Viertelstundenintervalle fehlen, doppelt vorkommen oder ungültig sind. Ein Klick auf einen Liefertag öffnet die zugehörigen Details.

Der **Verteilungsabgleich** prüft für den Einzeltag anhand der vorhandenen Tagessummen, ob die EG-Deckung (G.03) innerhalb von 0,001 kWh mit der eingebrachten Erzeugung abzüglich Überschuss (G.01T − P.01T) übereinstimmt. Bei einer Abweichung zeigt die Ansicht die Differenz, den Liefertag, den Mandanten und die relevanten Anker für die Rückmeldung an die Betreuung. [Auftrag zur Datenqualität](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#zuständigkeiten)

Das **Importprotokoll** zeigt in der Admin-Ansicht die letzten 20 abgeschlossenen Importversuche aus PostgreSQL. Pro Liefertag stehen dort Beginn in Wiener Zeit, Dauer, Importart, Ergebnis und Anzahl gelesener, fehlender und geänderter Datensätze. Bei einer Wiederholung ohne Änderungen steht bei „Geänderte Register“ eine Null. Fehler erscheinen mit einer kurzen Ursache.

![Datenqualität mit Einzeltag und Ergebnissen der Von-bis-Prüfung](screenshots/05-datenqualitaet.png)

![Ausschnitt aus dem Importprotokoll mit Dauer, Ergebnis und geänderten Registern](screenshots/12-importprotokoll.png)

## Zählpunkte

Die Liste zeigt Zählpunkte aus den Stammdaten auch ohne Messreihe. Für den gewählten Liefertag unterscheidet sie **Keine Teilnahme**, **Noch keine Messreihe**, **Noch keine Messwerte** und vorhandene Messwerte mit ihrem Prüfstatus. Über die Suche sind Zählpunktname und -nummer auffindbar.

![Zählpunktliste mit Suche und Prüfstatus pro Liefertag](screenshots/06-zaehlpunkte.png)

## Grundabrechnung

Für den gewählten Liefertag zeigt die Tabelle gedeckten Verbrauch, verteilte Erzeugung, die Euro-Vorschau und die Anzahl berücksichtigter, fehlender und ausgeschlossener Intervalle.

Unter **Zählpunkte mit Hinweisen** stehen fehlende Viertelstunden, ausgeschlossene Qualitätswerte und offene Kundenzuordnungen. Bei **Keine Teilnahme an diesem Liefertag** erwartet die Abrechnung für den Zählpunkt keine Messwerte. Die Kundensummen verwenden die Viertelstunden aus den in OctoMesh hinterlegten Teilnahmezeiträumen. Kunden bleiben sichtbar, auch wenn am ausgewählten Tag keine abrechenbaren Werte vorliegen. Eine fehlende Menge erscheint als `–`. Ein tatsächlich gemessener Nullwert erscheint als 0 kWh. [Geprüftes Abrechnungsbeispiel](m3-testprotokoll.md#lokale-ergebnisse)

![Grundabrechnung mit Energiewerten und Euro-Vorschau je Kunde](screenshots/07-grundabrechnung.png)

### Lokale Marktabrechnung

Im lokalen Admin-Dashboard unter **Marktabrechnung (lokaler Test)** die Option **Abgeschlossene IMC-Geschäfte** auswählen und **Grundabrechnung laden** anklicken. **Marktanteile je Kunde · IMC** zeigt den Betrag aus dem Testmarkt und die eigene Positions-ID. Bei vollständiger Messbasis und Kundenzuordnung zeigt die Ansicht auch die Aufteilung nach OctoMesh-Messwerten. Vor dem Abschluss meldet sie, dass die Abrechnung des Marktes noch aussteht.

Unter **Bestätigte Position und Ist** steht die eingereichte Netto-Position aus IMC neben der gespeicherten D+1-Tagesbilanz desselben Liefertags. Für den **26.10.2026** sind das **−476,265 kWh** und **−487,425 kWh**. Die Differenz **Ist minus Position** beträgt **−11,160 kWh**. Der Bedarf war damit um **11,160 kWh** höher als gemeldet. Fehlt die vollständige Ist-Bilanz, bleibt die Differenz offen und der Marktabschluss ist weiterhin sichtbar.

![Lokaler IMC-Abschluss mit Vergleich der bestätigten Position und der Ist-Bilanz](screenshots/11-imc-marktabrechnung.png)

Mit **EG kauft Energie** oder **EG verkauft Energie** lassen sich die festen Simulationsbeispiele unabhängig vom Testmarkt anschauen. Die Tabelle **Marktanteile je Kunde · Simulation** zeigt dabei Messbasis, Marktkosten oder Markterlös.

Für den **24.10.2026** verteilt **EG kauft Energie** den simulierten Betrag von **14,00 €** auf zwölf Verbraucher. **EG verkauft Energie** verteilt **8,00 €** auf vier Erzeuger. Beide Fälle verwenden echte OctoMesh-Messwerte als Verteilungsgrundlage. Die Screenshots dokumentieren die korrigierte Kundenzuordnung zum damaligen Stand. Beim [erneuten Abruf](m3-testprotokoll.md#prüfung-am-12122026) erschienen sieben Punkte mit **Keine Teilnahme an diesem Liefertag**.

Fehlen Messwerte bei einem teilnehmenden Punkt, bleibt die endgültige Zuordnung offen. Die Vorschau zeigt **vorläufige** Beiträge für die übrigen Kunden mit vollständiger Messbasis, sofern die Kundenzuordnung eindeutig ist. Auf ausdrücklichen Klick zeigt **Mit Beispielwerten testen** dieselbe Rechenregel an zwei fiktiven Kunden. [Verteilungsregel und Datenvertrag](schnittstellen.md#marktgeschäfte-in-der-lokalen-abrechnung)

### Kundenverlauf

Die Kundenauswahl öffnet den **30-Tage-Verlauf**. Das Diagramm zeigt die Energiemengen, die Tabelle enthält zusätzlich die Qualitätsangaben für jeden Tag.

![Kundenverlauf mit Energiediagramm und Tageswertetabelle](screenshots/08-kundenverlauf.png)

## Prognose und Handel

Die folgenden Schritte sind ausschließlich lokal mit dem Partnersimulator getestet. In FH fehlen die Partnerziele und der Positionsversand ist gesperrt. Die Ansicht führt vom Prognoseauftrag über das Ergebnis zur abgeleiteten Position. Im lokalen Beispiel für den **26.10.2026** zeigt die grüne Bestätigungskarte den Liefertag, die Bedarfsmenge, den Positionsstatus und die Positions-ID.

Nach dem Positionsversand auf **Testmarkt abschließen** und danach auf **Geschäfte in der Abrechnung ansehen** klicken. Für den **26.10.2026** liefert der lokale IMC-Testdienst einen Abschluss über **476,265 kWh** und **66,68 €**. Nach der korrigierten Kundenzuordnung verteilt die Mitgliederabrechnung die **66,68 €** auf zwölf Verbraucher. Der lokale Testmarkt hält Positionen und Abschlüsse bis zum Neustart seines Dienstes im Arbeitsspeicher.

Sobald das Prognoseergebnis vorliegt, zeigt **Prognose und Ist** die prognostizierte und die in PostgreSQL gespeicherte Ist-Nettoenergie desselben Liefertags. Die **absolute Abweichung** zeigt den Abstand in kWh. Die darunterstehende Rechnung **Ist − Prognose** zeigt zusätzlich die Richtung. Der Vergleich bleibt ohne Ist-Wert, wenn die Tagesbilanz fehlt oder unvollständig ist. Im lokalen Beispiel stehen **−476,265 kWh Prognose**, **−487,425 kWh Ist** und **11,160 kWh absolute Abweichung**. [M3-Testprotokoll](m3-testprotokoll.md)

![Prognoseauftrag, Ergebnis und Bestätigung durch den lokalen Testmarkt](screenshots/09-prognose-und-handel.png)

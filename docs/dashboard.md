# EG-AA-Dashboard

[Start](../README.md) · [Architektur](architektur.md) · [Betrieb](betrieb.md) · [Schnittstellen](schnittstellen.md) · [Projektstand](projektstand.md)

Die Screenshots zeigen die lokale EG-AA-Anwendung mit Messdaten aus der Laborumgebung. Zählpunkt-, Kunden- und Positionskennungen sind in den Bildern anonymisiert. Der Handelsablauf verwendet den lokalen Testmarkt.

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

Im [lokalen Dashboard](http://127.0.0.1:8000/dashboard) öffnet **Admin** die vollständige Betreiberansicht. **Mitglied-Demo** öffnet **Meine Messreihen** mit der Viertelstundenprüfung für einen fest zugeordneten Demo-Haushalt. Beim Start ist der Testtag **23.10.2026** ausgewählt. Über **Messreihen prüfen** lässt sich auch ein anderer Liefertag prüfen.

Die lokale Rollenwahl gilt pro Browser-Sitzung. Das Backend verweigert dem Demo-Mitglied sowohl die Gesamtsicht als auch eine Messreihe außerhalb seines Zählpunkts. Der lokale Eintrag `EG_DASHBOARD_DEMO_ZAEHLPUNKT` in `.env` enthält die OctoMesh-Zählpunkt-ID des Demo-Haushalts. Die Rollenwahl steht nur im lokalen Entwicklungsmodus zur Verfügung. [Benutzer- und Dienstzugriffe](schnittstellen.md#benutzer-und-dienstzugriffe)

## Übersicht

Für den gewählten Liefertag sind Nettoenergie, Zählpunkte und vollständige Messreihen direkt sichtbar. Darunter folgen Datenstand, letzter Import und der Nettoverlauf der letzten 30 gespeicherten Tage.

![Übersicht mit Liefertag, Datenqualität und 30-Tage-Nettoverlauf](screenshots/01-uebersicht.png)

## Tagesbilanz

**Einzelner Tag** zeigt die Nettoenergie und teilt den Verbrauch in gedeckte und ungedeckte Energie auf. Der Deckungsanteil ist als Balken sichtbar.

![Tagesbilanz mit Nettoenergie und Aufteilung des Verbrauchs](screenshots/02-tagesbilanz.png)

Mit **30 Tage**, **90 Tage**, **365 Tage** und **Alle Daten** lässt sich der gespeicherte Nettoverlauf bis zu einem gewählten Liefertag prüfen. Einzelwerte stehen unter **Tageswerte als Tabelle**.

![Tagesbilanz mit einem vollständigen 365-Tage-Nettoverlauf](screenshots/03-tagesbilanz-zeitraum.png)

## Energieprofile

Das obere Diagramm vergleicht Verbrauch, Erzeugung und EG-Deckung je Monat. Darunter stehen Deckungsgrad und Überschussquote als Monatsverläufe und als Gesamtauswertung für den gewählten Zeitraum.

![Monatliche Energieprofile mit Balkendiagramm und Quotenverläufen](screenshots/04-energieprofile.png)

## Datenqualität

Die Einzeltagsprüfung zeigt vollständige und auffällige Messreihen. **Datenqualität von–bis** prüft direkt in OctoMesh, ob Viertelstundenintervalle fehlen, doppelt vorkommen oder ungültig sind. Ein Klick auf einen Liefertag öffnet die zugehörigen Details.

![Datenqualität mit Einzeltag und Ergebnissen der Von-bis-Prüfung](screenshots/05-datenqualitaet.png)

## Zählpunkte

Die Liste gruppiert die Messreihen nach Zählpunkt und zeigt ihren Prüfstatus für den gewählten Liefertag. Über die Suche sind Zählpunktname und -nummer auffindbar.

![Zählpunktliste mit Suche und Prüfstatus pro Liefertag](screenshots/06-zaehlpunkte.png)

## Grundabrechnung

Für den gewählten Liefertag zeigt die Tabelle gedeckten Verbrauch, verteilte Erzeugung, die Euro-Vorschau und die Anzahl berücksichtigter, fehlender und ausgeschlossener Intervalle.

![Grundabrechnung mit Energiewerten und Euro-Vorschau je Kunde](screenshots/07-grundabrechnung.png)

Die Kundenauswahl öffnet den **30-Tage-Verlauf**. Das Diagramm zeigt die Energiemengen, die Tabelle enthält zusätzlich die Qualitätsangaben für jeden Tag.

![Kundenverlauf mit Energiediagramm und Tageswertetabelle](screenshots/08-kundenverlauf.png)

## Prognose und Handel

Die Ansicht führt vom Prognoseauftrag über das Ergebnis zur abgeleiteten Position. Im lokalen Beispiel für den **26.10.2026** zeigt die grüne Bestätigungskarte den Liefertag, die Bedarfsmenge, den Positionsstatus und die Positions-ID.

![Prognoseauftrag, Ergebnis und Bestätigung durch den lokalen Testmarkt](screenshots/09-prognose-und-handel.png)

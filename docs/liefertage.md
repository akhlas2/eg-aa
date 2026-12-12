# Liefertage, D+1 und unvollständige Messwerte

[Projektstand](projektstand.md) · [Importbetrieb](betrieb.md#fh-import-prüfen) · [Partnerverträge](schnittstellen.md)

## Zeitachse und Zuständigkeit

**D** ist der Wiener Kalendertag der Erzeugung und des Verbrauchs. **D−2** ist der späteste Liefertag, dessen Historie in die Prognose für D einfließen darf. **D−1** ist der Vortag von D, in dem wir die Day-Ahead-Position vorbereiten. Der konkrete Marktschluss kommt vom gewählten IMC-Markt. **D+1** ist der Folgetag von D. Die Lab-Plattform simuliert dann den abgeschlossenen Vortag, friert Meldungen nach Meldeschluss ein und schreibt abends dessen Verteilung.

| Schritt für den gewählten Tag D | Zuständigkeit | Zeitpunkt im Wiener Dezember |
| --- | --- | --- |
| Simulierte Rohmesswerte (Verbrauch und Erzeugung, `G.01`) | Lab-Plattform. Für eigene Zähler meldet das Team Testwerte. | D+1 ab 05:30 Uhr (04:30 UTC) |
| Meldeschluss für eigene Zähler | Lab-Plattform | D+1 06:00 Uhr Wiener Zeit |
| Verteilung (Eigendeckung `G.03`, eingebrachte Erzeugung `G.01T`, Überschuss `P.01T`) | Lab-Plattform | D+1 ab 21:00 Uhr (20:00 UTC) |
| Automatischer PostgreSQL-Import der Tagessummen | EG-AA. Der Dienst prüft alle fünf Minuten. | D+1 ab 21:30 Uhr (20:30 UTC) |

Die drei Schritte mit UTC-Zeit liegen im Wiener Sommer eine Stunde später. Die genannten Zeiten sind geplante Zeitpunkte. Ob Werte da sind, zeigt der Abruf. Der Meldeschluss bleibt bei 06:00 Uhr Ortszeit. Der Wiener Kalendertag hat normalerweise 96 Viertelstunden, an den Zeitumstellungstagen 92 oder 100. [FH-Kurs · Daten und Simulation](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/04-daten-und-simulation.md) · [FH-Kurs · Eigene Zähler und Meldeschluss](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/05-eigene-zaehler.md) · [FH-Kurs · Zuständigkeiten](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md)

| Für die Prognose und Position von D | D−2 · Historie maximal bis | D−1 · Position vorbereiten | D+1 · Rohdaten 05:30, Verteilung 21:00, Import 21:30 |
| --- | --- | --- | --- |
| 07.12.2026 | 05.12. | 06.12. | 08.12. |
| 08.12.2026 | 06.12. | 07.12. | 09.12. |
| 09.12.2026 | 07.12. | 08.12. | 10.12. |
| 10.12.2026 | 08.12. | 09.12. | 11.12. |

```mermaid
flowchart TB
    A["Vollständige EG-Historie bis D−2"] -.-> B["Lokale Testprognose für D"]
    B -.-> C["EG-AA · Position am lokalen IMC-Testmarkt"]
    D["OctoMesh · Rohwerte am Morgen D+1"] --> P["EG-AA · vorläufige Rohmengen mit Abdeckung"]
    D --> V["Lab-Plattform · Verteilung am Abend D+1"]
    V --> E["EG-AA · Import und Vollständigkeitsprüfung"]
    E -->|vollständiges Ist| F["Ist-Vergleich"]
    E -->|Lücken| G["Unvollständig anzeigen und nachprüfen"]
    V -->|L1 und L2 je Mitglied| H["Grundabrechnung"]
    C -.-> F
```

## Fehlende Werte und Abrechnung

Laut Kursseite 3 gilt: „Abgerechnet wird nur L1 und L2.“ L1 ist gemessen, L2 interpoliert, L3 geschätzt und Manual manuell korrigiert. Aus der Zulassung von L2 folgt keine Berechtigung für EG-AA, eigene Schätzwerte als L2 zu kennzeichnen oder die offizielle Verteilung zu erzeugen. Laut Kursseite 8 betreibt die Laborplattform den D+1-Lauf. EG-AA erkennt Lücken, zeigt sie an und meldet sie der Betreuung. Eine abrechenbare Ersatzwertbildung durch EG-AA bleibt mit der Betreuung zu klären. [FH-Kurs · Register und Qualität](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/03-energiegemeinschaft-fachlich.md#register-und-kennzahlen) · [FH-Kurs · Aufgaben der EG](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#zuständigkeiten)

| Verfahren | Eignung für EG-AA |
| --- | --- |
| Lineare Interpolation | Kann kurze Lücken grob überbrücken. Sprünge bei Bezug oder PV können die Schätzung verzerren. Ohne bestätigte Freigabe und Herkunft keine Anwendung für L2, Abrechnung oder Verteilung. |
| Ersatzwert aus der Historie | Kann Schätzungen für einen Prognoseversuch liefern, hängt aber von Wetter, Lastprofil und Teilnahme ab. AIT entscheidet über dokumentierte Prognose-Fallbacks nach Vertrag. EG-AA ersetzt damit keine gemeldete Ist-Menge. |
| Nur vollständige Zählpunkte oder vollständig abgedeckte Zeitintervalle | Liefert einen klar begrenzten Ausschnitt. Bei einem vollständig ausgefallenen Zählpunkt blieben auf Gemeinschaftsebene unter Umständen keine Zeitintervalle mit vollständiger Abdeckung. Vollständige Reihen und fehlende Zeitintervalle lassen sich unter **Datenqualität** einzeln prüfen. |
| **Gewählt · vorläufige Rohmengen aus vorhandenen L1/L2-Intervallen** | Summiert die tatsächlich verfügbaren `G.01`-Werte getrennt für Verbrauch und Erzeugung. Zeigt je Richtung verwendete und erwartete Viertelstunden. Ein vollständig ausgefallener, teilnehmender Zählpunkt erhöht nur das Soll. Eine komplett unbeobachtete Richtung zeigt einen Gedankenstrich. Ein gemessener Nullwert ergibt 0 kWh. |

Beispiel mit zwei Verbrauchszählern. Ein Zähler hat 96 gültige Werte mit zusammen 24 kWh. Beim zweiten sind 92 Werte mit zusammen 19 kWh verfügbar. Die Vorschau zeigt **43 kWh · 188/192 Viertelstundenwerte**. Für die vier fehlenden Werte wird keine Menge angesetzt. Bei einer vollständig fehlenden zweiten Reihe zeigt dieselbe Rechnung **24 kWh · 96/192**.

Die Vorschau speichert keine Ersatzwerte. Sie zeigt weder Nettoenergie noch eine neu berechnete Eigendeckung oder einen Überschuss für den unvollständigen Tag. Die vollständige Tagesbilanz braucht die OctoMesh-Verteilungsregister und die erwarteten Messreihen. Die Datenbank-Historie und der Ist-Vergleich verwenden weiterhin vollständige Tagesbilanzen. AIT erhält aggregierte, freigegebene Historie bis D−2. Im lokalen Vertragstest erhält der IMC-Simulator die Tagesposition aus der Prognose und liefert die bestätigten Geschäfte für die spätere Zuordnung. Nachträgliche Messwerte können die Ist-Auswertung und eine darauf gestützte Abrechnung verbessern. Bestätigte Handelsabschlüsse werden dadurch nicht neu berechnet. [FH-Kurs · Prognose bis D−2](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/09-team-prognose.md) · [FH-Kurs · Handelsvertrag](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/10-team-handelsplattform.md) · [AIT v1.0 und IMC v0.3.1](schnittstellen.md)

## Anzeige und Nachimport

Die Einzeltagsansicht zeigt die OctoMesh-Phase und den PostgreSQL-Status separat. Geplanter Rohdaten- und Verteilungstermin werden bei ausstehenden Schritten angezeigt. Eine überfällige Verteilung, fehlende Intervalle, ein echter Abruffehler und ein fehlgeschlagener Tagesimport tragen unterschiedliche Meldungen. Bei der Beschreibung „vollständig“ ist die Intervallabdeckung gemeint. Weicht die Plattformqualität von L1/L2 ab, weist das Dashboard darauf hin.

Die Ist-Felder erlauben höchstens heute in `Europe/Vienna`. Der laufende Tag erhält einen eigenen Status. Das Datum für Prognose und Handel kann weiterhin in der Zukunft liegen. Die Zeitraumdiagramme und gespeicherten Energieprofile bleiben an ihre PostgreSQL-Daten gebunden. Die Grundabrechnung bleibt auf die offiziellen Verteilungsregister und L1/L2 je Kunde beschränkt. Fehlende Werte eines Teilnehmers beeinflussen die eigenen und gemeinschaftlichen Vollständigkeitsnachweise. Das System verteilt keine Ersatzmengen auf andere Mitglieder.

Der FH-Importer liest täglich sieben abgeschlossene Tage erneut. Eintreffende Werte werden je Liefertag und Register in PostgreSQL aktualisiert. Der nächste Abruf zeigt die vorhandene Bilanz und blendet die Vorschau aus, sobald der Tag vollständig ist. Ein fehlgeschlagener technischer Import wird nach fünf Minuten wieder versucht. Für nachgelieferte Werte außerhalb des Wiederholungsfensters steht der [gezielte Nachimport](betrieb.md#fh-import-prüfen) bereit.

## Nachweis im Dezember

Der [Abgleich vom 12.12.](m3-testprotokoll.md#prüfung-am-12122026) bestätigt die Lücke am 06.12. erneut. Die folgenden Beobachtungen stammen aus der damaligen Vorführung und dem Test am 09.12.

- **06.12.** Drei neu teilnehmende Reihen beginnen fachlich um Mitternacht Wien. OctoMesh liefert je Rohreihe 92 von 96 Werten. Die fehlenden Endzeitstempel sind 00:15, 00:30, 00:45 und 01:00 Uhr Wiener Zeit. Der hinterlegte UTC-Teilnahmebeginn `05.12. 23:00Z` entspricht korrekt `06.12. 00:00` in Wien. Schon der direkte Archivabruf hat die Lücke. Weshalb OctoMesh die erste Stunde nicht geliefert hat, ist plattformseitig noch zu klären. Im FH-Dashboard zeigte die Vorschau **1244/1248** Verbrauchs- und **568/576** Erzeugungswerte.
- **07.12.** Die FH-Demo lieferte eine vollständige Bilanz. Die Tagessummen waren gespeichert und die vorläufige Anzeige ausgeblendet.
- **08.12.** Vor dem D+1-Termin zeigte die FH-Demo vollständige Rohmengen mit **1440/1440** Verbrauchs- und **768/768** Erzeugungswerten, ausstehende Verteilung und noch nicht fälligen Import.
- **09.12. und 10.12.** Beim FH-Test am 09.12. erkannte die API den laufenden Tag und den zukünftigen Tag getrennt.
- **Tests.** 171 Backend-Tests mit isoliertem PostgreSQL, einschließlich Nachmeldung und Korrektur. Der lokale Chromium-Test prüfte die Rohmengen mit Abdeckung, die ausgeschlossene Zukunft bei Ist-Ansichten, den freien Prognosetermin und das Umschalten zur vollständigen Ansicht.

Die historische FH-Sichtprüfung erfolgte in der Rollen-Demo unter **Übersicht**, **Tagesbilanz → Einzelner Tag** und **Datenqualität**. Nach dem Rückbau der Demo läuft die aktuelle FH-Prüfung über [Importer-Logs und PostgreSQL](betrieb.md#fh-import-prüfen). Bei einer Lückenmeldung an die Betreuung Liefertag, Mandant, Register und Ankerkennung mitgeben.

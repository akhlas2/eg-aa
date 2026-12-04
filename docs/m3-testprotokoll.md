# M3-Testprotokoll · EG-AA

[Projektstand](projektstand.md) · [Lokaler Betrieb](betrieb.md#lokal-starten) · [Schnittstellen](schnittstellen.md) · [FH-Bereitstellung](fh-deployment.md)

**Lokaler Prüflauf am 04.12.2026.** EG-AA läuft in WSL. Die Abrechnung verwendet historische OctoMesh-Messdaten. Für die Prognose und den Testmarkt laufen lokale Partnerdienste. Die Zugriffsmatrix wird mit lokal signierten Testtokens geprüft. [Teamaufgaben M3](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/08-team-energiegemeinschaft.md#aufgaben-nach-meilenstein) · [Kursüberblick M3](https://github.com/fhgerald/vsct-lab-studierende/blob/main/docs/01-ueberblick.md#meilensteine)

## Lokale Ergebnisse

| Prüfung | Beobachtung |
|---|---|
| Grundabrechnung am 24.10.2026 | Erneuter Abruf über die lokale Dashboard-API mit OctoMesh-Daten am 04.12.2026. Für 16 Kunden ergeben sich 816,124 kWh gedeckter Verbrauch (G.03) und 816,124 kWh verteilte Erzeugung (G.01T − P.01T). 1.536 berücksichtigte, 0 fehlende und 0 wegen der Qualität ausgeschlossene Intervalle. |
| Stammdaten und Abrechnung | Die zwei später angelegten Testzählpunkte nehmen an diesem historischen Liefertag nicht teil. Das Dashboard weist sie gesondert aus. Der Abrechnungslauf meldet 0 Zählpunkte ohne Kundenzuordnung. |
| Qualitäten L1 und L2 | Der automatisierte Test berücksichtigt L1/L2 und weist einen L3-Wert als ausgeschlossenen Wert und eine Lücke separat aus. Bei der Erzeugung wird der Überschuss je Viertelstunde abgezogen. |
| AIT-Datenzugriff | HTTP 401 ohne Schlüssel, HTTP 200 mit Testschlüssel am EG-Historienabruf. Für den Liefertag 26.10.2026 reichen die verwendeten Daten bis 24.10.2026 (D−2). |
| Testprognose und Position | Der lokale Auftrag wechselte von `PENDING` zu `DONE`. Der Prognosewert −476,265 kWh erzeugte eine Position über 476,265 kWh Bedarf. Der lokale Testmarkt antwortete mit `OPEN`. Wiederholung lieferte dieselbe Positions-ID. |
| Beispiel Prognose gegen Ist | Für den 26.10.2026 betrug die Ist-Nettoenergie −487,425 kWh. Die Differenz zur lokalen Testprognose war absolut **11,160 kWh**. Dies ist der Fehler eines Beispieltags des Testdienstes. Die Fehlerkennzahl der tatsächlichen AIT-Prognose wird beim FH-Lauf erfasst. |
| EG-AA-Zugriffsmatrix | Signierter lokaler Admin-Token für EG-AA erhält HTTP 200. Ein gültig signierter Testtoken eines fremden Mandanten bekommt HTTP 403, bevor die Datenabfrage startet. Ein Mitglied darf die eigene Messreihe sehen und erhält HTTP 403 für fremde Reihen und die Gesamt-Grundabrechnung. Ein abgelaufener Token wird mit HTTP 401 abgewiesen. |

Die Euro-Vorschau verwendet die aktuell hinterlegten Demosätze. Für M3 belegen die kWh-Summen und Qualitätszähler die Grundabrechnung.

## Lokal wiederholen

1. Das [Dashboard lokal starten](betrieb.md#lokal-starten). Im Browser den Reiter **Grundabrechnung** öffnen, **24.10.2026** wählen und die Grundabrechnung laden.
2. Im Reiter **Prognose und Handel** das lokale Beispiel **26.10.2026** wählen. Die Prognose anfragen, das Ergebnis abrufen und danach die Position ausdrücklich an den lokalen Testmarkt senden.
3. Im Abschnitt **Prognose und Ist** die prognostizierte Nettoenergie, die gespeicherte Ist-Nettoenergie und **11,160 kWh** absolute Abweichung prüfen. Die zugrunde liegende Ist-Nettoenergie lässt sich in **Tagesbilanz** für den 26.10.2026 aufrufen.
4. Die reproduzierbaren API- und Rollenprüfungen in einem zweiten Ubuntu-Terminal ausführen.

```bash
cd ~/projekte/eg-aa
.venv/bin/python -m pytest -q backend/test_grundabrechnung.py backend/test_oidc_api.py backend/test_ait_tagessummen.py backend/test_partner.py
bash scripts/test-lokal.sh
```

## Nachweise für den gemeinsamen FH-Lauf

| Aufgabe | Nachweis bei der Abnahme |
|---|---|
| Betrieb | Eigene EG-AA-Anwendung im Namespace `grp-eg-aa` bereitstellen. Anfrage und Ablauf in Dash0 wiederfinden. |
| AIT-Integration | Historienzugriff mit vereinbartem Dienstzugang prüfen. AIT-Auftrag und Ergebnis zum vereinbarten historischen Liefertag dokumentieren. Datenstand D−2 und die zugehörige Fehlerkennzahl festhalten. |
| Testmarkt | Die Tagesposition aus der erhaltenen Prognose für den vorgegebenen Liefertag senden. Bestätigung mit Menge, Richtung und Positions-ID sichern. Teilnahme von mindestens zwei Gemeinschaften im gemeinsamen Lauf mit der Betreuung koordinieren. |
| Zugriffsmatrix | Mit freigegebenen FH-Testidentitäten erlaubte Rollen und die Ablehnung eines fremden Mandantentokens am eigenen EG-AA-Dienst nachweisen. Datum, Route, Rolle und HTTP-Status erfassen. |

Labor 4b hat einen eigenen Nachweis. Die Meldung echter Testzählpunkte und der Abgleich der Verteilung D+1 folgen nach der Freischaltung des Meldezugangs. [Labor 4b und Meldeablauf](betrieb.md#labor-4b--eigene-messwerte-melden)


import datetime as dt
from zoneinfo import ZoneInfo

ZEITZONE = ZoneInfo("Europe/Vienna")


def tagesfenster(datum: dt.date) -> tuple[dt.datetime, dt.datetime]:
    """Gibt die Wiener Tagesgrenzen in UTC zurück."""
    beginn = dt.datetime.combine(datum, dt.time.min, ZEITZONE)
    ende = dt.datetime.combine(datum + dt.timedelta(days=1), dt.time.min, ZEITZONE)
    return beginn.astimezone(dt.timezone.utc), ende.astimezone(dt.timezone.utc)


def erwartete_intervalle(datum: dt.date) -> int:
    """Berechnet die erwarteten Viertelstunden eines Wiener Kalendertags."""
    beginn, ende = tagesfenster(datum)
    dauer = ende - beginn
    return int(dauer.total_seconds() / 900)


def pruefe_vollstaendigkeit(datum: dt.date, vorhandene_werte: int) -> dict:
    """Prüft die Anzahl vorhandener 15-Minuten-Messwerte eines Zählpunkts."""
    erwartet = erwartete_intervalle(datum)

    if vorhandene_werte < 0:
        raise ValueError("Die Anzahl vorhandener Werte darf nicht negativ sein.")

    return {
        "datum": datum.isoformat(),
        "erwartete_intervalle": erwartet,
        "vorhandene_werte": vorhandene_werte,
        "fehlende_werte": max(0, erwartet - vorhandene_werte),
        "vollstaendig": vorhandene_werte == erwartet,
        "abdeckung_prozent": round(min(vorhandene_werte / erwartet * 100, 100), 2),
        "status": (
            "vollstaendig" if vorhandene_werte == erwartet
            else "unvollstaendig" if vorhandene_werte < erwartet
            else "zu_viele_werte"
        ),
    }



VIERTELSTUNDE = dt.timedelta(minutes=15)


def tagesintervalle(datum: dt.date):
    beginn, ende = tagesfenster(datum)
    return beginn, ende, {
        beginn + nummer * VIERTELSTUNDE
        for nummer in range(1, (ende - beginn) // VIERTELSTUNDE + 1)
    }


def pruefe_zeitstempel(
    datum: dt.date,
    zeitstempel: list[str],
    erwartet: set[dt.datetime] | None = None,
) -> dict:
    """Prüft die UTC-Endzeitstempel der am Liefertag erwarteten Viertelstunden."""
    _, _, tag = tagesintervalle(datum)
    volle_pruefung = erwartet is None
    if erwartet is None:
        erwartet = tag

    # Tatsächlich gelieferte Zeitstempel
    vorhanden = []

    for wert in zeitstempel:
        zeit = dt.datetime.fromisoformat(
            wert.replace("Z", "+00:00")
        ).astimezone(dt.timezone.utc)

        if volle_pruefung or zeit in erwartet or zeit not in tag:
            vorhanden.append(zeit)

    eindeutige = set(vorhanden)

    fehlend = sorted(erwartet - eindeutige)
    ausserhalb = sorted(eindeutige - erwartet)

    doppelte = len(vorhanden) - len(eindeutige)

    return {
        "datum": datum.isoformat(),
        "erwartete_intervalle": len(erwartet),
        "vorhandene_werte": len(vorhanden),
        "eindeutige_zeitstempel": len(eindeutige),
        "fehlende_intervalle": len(fehlend),
        "doppelte_zeitstempel": doppelte,
        "ungueltige_intervalle": len(ausserhalb),
        "vollstaendig": (
            not fehlend
            and not ausserhalb
            and doppelte == 0
        ),
        "fehlende_zeitstempel": [
            zeit.isoformat() for zeit in fehlend
        ],
    }

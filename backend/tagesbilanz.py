
"""Berechnung der Ist-Tagesbilanz einer Energiegemeinschaft."""

from decimal import Decimal


VERTEILUNGSREGISTER = ("1-1:2.9.0 G.03", "1-1:2.9.0 G.01T", "1-1:2.9.0 P.01T")
VERTEILUNGS_TOLERANZ_KWH = Decimal("0.001")


def pruefe_verteilung(register: dict) -> dict:
    """Vergleicht zugeteilte und nach Überschuss verbleibende Energie."""
    werte = [register.get(code, {}) for code in VERTEILUNGSREGISTER]
    if any(wert.get("anzahl_werte", 0) <= 0 or wert.get("kwh") is None for wert in werte):
        return {"status": "nicht_pruefbar"}
    gedeckt, eingespeist, ueberschuss = (Decimal(str(wert["kwh"])) for wert in werte)
    if not all(wert.is_finite() for wert in (gedeckt, eingespeist, ueberschuss)):
        return {"status": "nicht_pruefbar"}
    verteilt = eingespeist - ueberschuss
    differenz = gedeckt - verteilt
    return {
        "status": "stimmig" if abs(differenz) <= VERTEILUNGS_TOLERANZ_KWH else "abweichung",
        "gedeckt_kwh": float(gedeckt),
        "verteilt_kwh": float(verteilt),
        "differenz_kwh": float(differenz),
        "toleranz_kwh": float(VERTEILUNGS_TOLERANZ_KWH),
    }


def berechne_tagesbilanz(tagessummen: dict) -> dict:
    """Berechnet die Tagesbilanz aus den aggregierten Registern."""

    tage = tagessummen.get("tage", [])

    if len(tage) != 1:
        raise ValueError("Genau ein Liefertag wird erwartet.")

    tag = tage[0]
    register = tag.get("register", {})

    benoetigt = {
        "1-1:1.9.0 G.01",
        "1-1:2.9.0 G.03",
        "1-1:2.9.0 P.01T",
    }

    fehlende = benoetigt - register.keys()
    if fehlende:
        raise ValueError(
            f"Erforderliche Register fehlen: {sorted(fehlende)}"
        )

    def kwh(code: str) -> Decimal:
        return Decimal(str(register[code]["kwh"]))

    verbrauch = kwh("1-1:1.9.0 G.01")
    eigendeckung = kwh("1-1:2.9.0 G.03")
    ueberschuss = kwh("1-1:2.9.0 P.01T")

    fehlmenge = verbrauch - eigendeckung
    netto = ueberschuss - fehlmenge

    if netto > 0:
        position = "OFFER"
    elif netto < 0:
        position = "DEMAND"
    else:
        position = "BALANCED"

    return {
        "mandant": tagessummen.get("mandant"),
        "datum": tag["datum"],
        "verbrauch_kwh": float(verbrauch),
        "eigendeckung_kwh": float(eigendeckung),
        "ueberschuss_kwh": float(ueberschuss),
        "fehlmenge_kwh": float(fehlmenge),
        "netto_kwh": float(netto),
        "position": position,
        "menge_kwh": float(abs(netto)),
    }

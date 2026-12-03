
"""Berechnung der Ist-Tagesbilanz einer Energiegemeinschaft."""

from decimal import Decimal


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

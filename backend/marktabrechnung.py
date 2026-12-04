"""Ordnet abgeschlossene Tagesgeschäfte Mitgliedern zu."""

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Literal
from uuid import UUID, uuid5

from pydantic import AwareDatetime, BaseModel, Field, StrictBool

Marktseite = Literal["kauf", "verkauf"]
RICHTUNG = {"kauf": "PLATFORM_SELLS", "verkauf": "PLATFORM_BUYS"}
CENT = Decimal("0.01")
TEST_EG = UUID("de47cdd5-08a1-4ce8-92bf-ce0361a8061d")


class Tagesgeschaeft(BaseModel):
    id: UUID
    deliveryDate: dt.date
    intervalStart: None
    positionId: UUID
    energyCommunityId: UUID
    direction: Literal["PLATFORM_SELLS", "PLATFORM_BUYS"]
    fromReserve: StrictBool
    quantityKwh: Decimal = Field(gt=0, le=1_000_000, multiple_of=Decimal("0.001"))
    priceEurPerKwh: Decimal = Field(ge=0, le=100, multiple_of=Decimal("0.00001"))
    amountEur: Decimal = Field(ge=0, multiple_of=CENT)
    createdAt: AwareDatetime


class IMCTagesposition(BaseModel):
    id: UUID
    deliveryDate: dt.date
    intervalStart: None
    energyCommunityId: UUID
    type: Literal["DEMAND", "OFFER"]
    status: Literal["OPEN", "CLOSED", "PROCESSED", "CANCELLED", "REJECTED"]
    quantityKwh: Decimal = Field(gt=0, le=1_000_000, multiple_of=Decimal("0.001"))

    @property
    def seite(self) -> Marktseite:
        return "kauf" if self.type == "DEMAND" else "verkauf"

    @property
    def netto_kwh(self) -> Decimal:
        return -self.quantityKwh if self.type == "DEMAND" else self.quantityKwh


class IMCTagesabschluss(BaseModel):
    status: Literal["kein_markt", "markt_offen", "markt_fehler", "keine_position", "abgeschlossen"]
    lokal: bool
    position: IMCTagesposition | None = None
    geschaefte: list[Tagesgeschaeft] = Field(default_factory=list)


def verteile_cent(betrag: Decimal, gewichte: dict[str, Decimal]) -> dict[str, Decimal]:
    """Vergibt verbleibende Cent nach größtem Rest, bei Gleichstand nach Kundennummer."""
    cent = int(betrag / CENT)
    gesamt = sum(map(Fraction, gewichte.values()))
    anteile = {nummer: cent * Fraction(gewicht) / gesamt for nummer, gewicht in gewichte.items()}
    cent_je_kunde = {nummer: int(anteil) for nummer, anteil in anteile.items()}
    reihenfolge = sorted(anteile, key=lambda nummer: (cent_je_kunde[nummer] - anteile[nummer], nummer))
    rest = cent - sum(cent_je_kunde.values())
    return {
        nummer: CENT * (cent_je_kunde[nummer] + (rang < rest))
        for rang, nummer in enumerate(reihenfolge)
    }


def kundenanteile(betrag: Decimal, gewichte: dict[str, Decimal]) -> list[dict]:
    if not gewichte:
        return []
    anteile = verteile_cent(betrag, gewichte)
    return [
        {"kundennummer": nummer, "basis_kwh": gewichte[nummer], "betrag_eur": anteil}
        for nummer, anteil in sorted(anteile.items())
    ]


def pruefe_tagesgeschaefte(
    datum: dt.date, seite: Marktseite, gemeinschaft: UUID, position: UUID, geschaefte: list[Tagesgeschaeft],
) -> None:
    ids = set()
    for geschaeft in geschaefte:
        betrag = (geschaeft.quantityKwh * geschaeft.priceEurPerKwh).quantize(CENT, rounding=ROUND_HALF_UP)
        if (
            geschaeft.id in ids
            or geschaeft.energyCommunityId != gemeinschaft or geschaeft.positionId != position
            or geschaeft.deliveryDate != datum or geschaeft.direction != RICHTUNG[seite]
            or (seite == "verkauf" and geschaeft.fromReserve) or geschaeft.amountEur != betrag
        ):
            raise ValueError("Handelsabschluss passt nicht zur Tagesposition oder enthält einen falschen Betrag.")
        ids.add(geschaeft.id)


def berechne_marktabrechnung(
    datum: dt.date, seite: Marktseite, gemeinschaft: UUID, position: UUID,
    geschaefte: list[Tagesgeschaeft], kunden: list[dict], offene_zuordnung: bool,
) -> dict:
    pruefe_tagesgeschaefte(datum, seite, gemeinschaft, position, geschaefte)
    betrag = sum((geschaeft.amountEur for geschaeft in geschaefte), Decimal(0))
    gewichte = {
        kunde["kundennummer"]: kunde["markt_basis_kwh"]
        for kunde in kunden if kunde.get("markt_basis_kwh")
    }
    nummern = {kunde["kundennummer"] for kunde in kunden}
    status = "zugeordnet"
    if not geschaefte:
        status = "keine_geschaefte"
    elif len(nummern) != len(kunden) or offene_zuordnung or any(
        kunde.get("markt_basis_unvollstaendig") for kunde in kunden
    ):
        status = "messbasis_unvollstaendig"
    elif not gewichte:
        status = "keine_messbasis"

    return {
        "datum": datum,
        "seite": seite,
        "status": status,
        "betrag_eur": betrag,
        "menge_kwh": sum((geschaeft.quantityKwh for geschaeft in geschaefte), Decimal(0)),
        "geschaefte": geschaefte,
        "anteile": kundenanteile(betrag, gewichte) if status == "zugeordnet" else [],
    }


def ordne_imc_abschluss_zu(
    datum: dt.date, abschluss: IMCTagesabschluss, kunden: list[dict], offene_zuordnung: bool,
) -> dict:
    quelle = {"modus": "imc_test" if abschluss.lokal else "imc", "datum": datum}
    position = abschluss.position
    if position is None:
        return {**quelle, "status": abschluss.status}
    return {
        **quelle,
        "positions_id": position.id,
        "positionsmenge_kwh": position.quantityKwh,
        "positionsnetto_kwh": position.netto_kwh,
        **berechne_marktabrechnung(
            datum, position.seite, position.energyCommunityId, position.id,
            abschluss.geschaefte, kunden, offene_zuordnung,
        ),
    }


def simuliere_marktabrechnung(
    datum: dt.date, seite: Marktseite, kunden: list[dict], offene_zuordnung: bool,
) -> dict:
    """Spielt abgeschlossene Testgeschäfte im IMC-Format ohne Netzaufruf ein."""
    position = uuid5(TEST_EG, f"{datum}-{seite}")
    teilgeschaefte = (
        [(Decimal("80"), Decimal("0.14"), False), (Decimal("20"), Decimal("0.14"), True)]
        if seite == "kauf" else [(Decimal("80"), Decimal("0.10"), False)]
    )
    zeit = dt.datetime.combine(datum, dt.time(12), dt.timezone.utc)
    geschaefte = [
        Tagesgeschaeft(
            id=uuid5(position, str(index)), positionId=position, energyCommunityId=TEST_EG,
            deliveryDate=datum, intervalStart=None, direction=RICHTUNG[seite], fromReserve=reserve,
            quantityKwh=menge, priceEurPerKwh=preis,
            amountEur=(menge * preis).quantize(CENT, rounding=ROUND_HALF_UP), createdAt=zeit,
        )
        for index, (menge, preis, reserve) in enumerate(teilgeschaefte)
    ]
    ergebnis = berechne_marktabrechnung(
        datum, seite, TEST_EG, position, geschaefte, kunden, offene_zuordnung,
    )
    if (
        ergebnis["status"] == "messbasis_unvollstaendig" and not offene_zuordnung
        and len({kunde["kundennummer"] for kunde in kunden}) == len(kunden)
    ):
        vollstaendige_gewichte = {
            kunde["kundennummer"]: kunde["markt_basis_kwh"]
            for kunde in kunden
            if not kunde.get("markt_basis_unvollstaendig") and kunde.get("markt_basis_kwh")
        }
        ergebnis["vorlaeufige_anteile"] = kundenanteile(ergebnis["betrag_eur"], vollstaendige_gewichte)
    return {"modus": "simulation", **ergebnis}


def marktabrechnung_mit_beispielwerten(datum: dt.date, seite: Marktseite) -> dict:
    mengen = (30, 70) if seite == "kauf" else (20, 60)
    testkunden = [
        {"kundennummer": nummer, "markt_basis_kwh": Decimal(menge)}
        for nummer, menge in zip(("Beispiel A", "Beispiel B"), mengen)
    ]
    return {"messbasis": "Beispieldaten", **simuliere_marktabrechnung(datum, seite, testkunden, False)}

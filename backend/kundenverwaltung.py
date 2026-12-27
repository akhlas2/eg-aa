"""Verwaltung der EG-AA-Kundenkonten durch persönlich angemeldete EG-AA-Admins."""
import re
import secrets
from typing import Literal

import httpx
import psycopg
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

import portal_oidc as portal
from grundabrechnung import octomesh_abfrage, vollstaendige_liste
from kunden_lokal import (
    kontoschema, kundenanfrage, login_sperre, passworthash, sitzungen_beenden, startpasswort,
)
from octomesh_oauth import ASSETS_URL, TENANT, token
from permissions import Rolle
from tagessummen_db import verbinde_tagessummen

VERZEICHNIS = """
{ runtime { energyCommunityCustomer(first: 100) {
  totalCount pageInfo { hasNextPage }
  items { rtId customerNumber contact { firstName lastName companyName } }
} } }
"""


def nur_portal_admin(request: Request, response: Response):
    cfg = kundenanfrage(request)
    sitzung = portal.aktuelle_sitzung(request, cfg)
    if (not sitzung or not sitzung.id_token or sitzung.kundenkonto
            or sitzung.benutzer.rolle != Rolle.ADMIN or sitzung.benutzer.mandant != TENANT):
        raise portal.fehler(403, "Persönliche Admin-Anmeldung erforderlich.")
    if request.method != "GET" and (
        request.headers.get("origin") != cfg.origin or request.headers.get("x-eg-aa-action") != "1"
    ):
        raise portal.fehler(403, "Ungültiger Ursprung.")
    response.headers.update(portal.PRIVAT)


router = APIRouter(prefix="/dashboard/api/kundenkonten", include_in_schema=False,
                   dependencies=[Depends(nur_portal_admin)])


class Aenderung(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nummer: str = Field(pattern=r"^[0-9]{1,20}$")
    aktion: Literal["anlegen", "sperren", "freigeben", "passwort"]


def kundenverzeichnis():
    try:
        with httpx.Client(timeout=12, headers={"Authorization": f"Bearer {token()}"}) as client:
            daten = octomesh_abfrage(client, f"{ASSETS_URL}/tenants/{TENANT}/GraphQL", VERZEICHNIS)
        kunden = {}
        for eintrag in vollstaendige_liste(daten["runtime"]["energyCommunityCustomer"]):
            nr = eintrag["customerNumber"]
            if not re.fullmatch(r"[0-9]{1,20}", nr or "") or nr in kunden or not eintrag["rtId"]:
                raise ValueError("Kunde nicht eindeutig")
            kontakt = eintrag.get("contact") or {}
            name = kontakt.get("companyName") or " ".join(
                kontakt[key] for key in ("firstName", "lastName") if kontakt.get(key)
            )
            kunden[nr] = (eintrag["rtId"], name or "Kunde " + nr)
        return kunden
    except (httpx.HTTPError, RuntimeError, TypeError, KeyError, ValueError):
        raise portal.fehler(502, "OctoMesh-Kunden konnten nicht eindeutig ermittelt werden.") from None


@router.get("")
def konten():
    kunden = kundenverzeichnis()
    try:
        kontoschema()
        with verbinde_tagessummen() as db:
            lokal = {nr: (kennung, status) for nr, kennung, status in db.execute(
                """SELECT kundennummer, kunde_id,
                          CASE WHEN gesperrt THEN 'gesperrt'
                               WHEN start_gueltig_bis <= statement_timestamp() THEN 'abgelaufen'
                               ELSE 'aktiv' END
                   FROM lokale_kundenkonten WHERE mandant = %s""",
                (TENANT,),
            )}
    except (psycopg.Error, RuntimeError):
        raise portal.fehler(503, "Konten derzeit nicht verfügbar.") from None
    ergebnis = []
    for nr in sorted(kunden, key=int):
        kennung, name = kunden[nr]
        status = "fehlt"
        if nr in lokal:
            if lokal[nr][0] != kennung:
                status = "abweichend"
            else:
                status = lokal[nr][1]
        ergebnis.append({"nummer": nr, "name": name, "status": status})
    return {"kunden": ergebnis}


def speichern(nummer, kunde, aktion):
    geheim = None
    if aktion in ("anlegen", "passwort"):
        geheim = startpasswort()
        salz = secrets.token_bytes(16)
        digest = passworthash(geheim, salz)
    schluessel = (TENANT, nummer, kunde)
    with verbinde_tagessummen() as db:
        if aktion == "anlegen":
            db.execute("""INSERT INTO lokale_kundenkonten
                          (mandant, kundennummer, kunde_id, salz, passworthash)
                          VALUES (%s, %s, %s, %s, %s)""", (*schluessel, salz, digest))
        else:
            if aktion == "passwort":
                cursor = db.execute("""UPDATE lokale_kundenkonten SET salz = %s, passworthash = %s,
                    start_gueltig_bis = DEFAULT
                    WHERE mandant = %s AND kundennummer = %s AND kunde_id = %s""",
                    (salz, digest, *schluessel))
            else:
                sperren = aktion == "sperren"
                cursor = db.execute("""UPDATE lokale_kundenkonten SET gesperrt = %s
                    WHERE mandant = %s AND kundennummer = %s AND kunde_id = %s AND gesperrt <> %s""",
                    (sperren, *schluessel, sperren))
            if cursor.rowcount != 1:
                raise portal.fehler(409, "Kontostand geändert. Bitte Liste aktualisieren.")
    if aktion in ("sperren", "passwort"):
        sitzungen_beenden(nummer, kunde)
    return {"passwort": geheim} if geheim else {"ok": True}


@router.post("")
def konto_aendern(auftrag: Aenderung):
    eintrag = kundenverzeichnis().get(auftrag.nummer)
    if not eintrag:
        raise portal.fehler(404, "Kundennummer nicht gefunden.")
    try:
        # Gleiche Sperre wie die Passwortprüfung, bis alle alten Sitzungen beendet sind.
        with login_sperre:
            kontoschema()
            return speichern(auftrag.nummer, eintrag[0], auftrag.aktion)
    except psycopg.errors.UniqueViolation:
        raise portal.fehler(409, "Konto bereits vorhanden. Bitte Liste aktualisieren.") from None
    except (psycopg.Error, RuntimeError):
        raise portal.fehler(503, "Das Konto konnte nicht geändert werden.") from None

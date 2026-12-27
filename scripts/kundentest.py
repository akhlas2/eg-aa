"""Ein Testkonto für einen bestehenden EG-AA-Kunden nur in der lokalen DB anlegen."""
import argparse
import os
from pathlib import Path
import secrets

import httpx

from kunden_lokal import kontoschema, passworthash, startpasswort
from grundabrechnung import STAMMDATEN, octomesh_abfrage, vollstaendige_liste
from octomesh_oauth import ASSETS_URL, TENANT, token
from tagessummen_db import verbinde_tagessummen


def einrichten(nummer):
    if (TENANT != "eg-aa" or not nummer.isascii() or not nummer.isdecimal()
            or os.getenv("EG_POSTGRES_HOST", "127.0.0.1") != "127.0.0.1"
            or os.getenv("EG_POSTGRES_PORT", "55432") != "55432"
            or os.getenv("OIDC_POST_LOGOUT_REDIRECT_URI") != "http://localhost:8000/"):
        raise SystemExit("Nur für lokale EG-AA-Kundennummern.")
    with httpx.Client(timeout=15, headers={"Authorization": f"Bearer {token()}"}) as client:
        daten = octomesh_abfrage(client, f"{ASSETS_URL}/tenants/{TENANT}/GraphQL", STAMMDATEN)
    (kunde,) = [k["rtId"] for k in vollstaendige_liste(daten["runtime"]["energyCommunityCustomer"])
                if k["customerNumber"] == nummer]
    ziel = Path.home() / ".config" / "eg-aa" / f"kunde-{nummer}.passwort"
    ziel.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    geheim = startpasswort()
    salz = secrets.token_bytes(16)
    digest = passworthash(geheim, salz)
    kontoschema()
    with verbinde_tagessummen() as db:
        db.execute("""INSERT INTO lokale_kundenkonten
                      (mandant, kundennummer, kunde_id, salz, passworthash)
                      VALUES (%s, %s, %s, %s, %s)""", (TENANT, nummer, kunde, salz, digest))
        with open(ziel, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as f:
            f.write(geheim)
    print("Testkonto angelegt. Lokale Passwortdatei:", ziel)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kundennummer")
    einrichten(parser.parse_args().kundennummer)

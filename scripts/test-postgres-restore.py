"""Sichert das lokale EG-AA-PostgreSQL und prüft die Kopie in einem Testcontainer."""

import hashlib
import os
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from tagessummen_db import verbinde_tagessummen

PROJEKT = Path(__file__).resolve().parents[1]
COMPOSE = ("docker", "compose", "-p", "eg-aa")
DATENBANK = ("-U", "eg_aa", "-d", "eg_aa")
TABELLEN = {
    "tagessummen": 'mandant COLLATE "C", liefertag, zaehlpunkt COLLATE "C", register COLLATE "C"',
    "viertelstunden": 'mandant COLLATE "C", liefertag, zaehlpunkt COLLATE "C", register COLLATE "C", intervall_ende, revision',
    "importstatus": 'mandant COLLATE "C"',
    "importlaeufe": "id",
}


def kommandotext(*args):
    return subprocess.check_output(args, cwd=PROJEKT, stdin=subprocess.DEVNULL, text=True).strip()


def kopierabfrage(tabelle, sortierung):
    return f"COPY (SELECT * FROM public.{tabelle} ORDER BY {sortierung}) TO STDOUT (FORMAT binary)"


def pruefsumme(bloecke):
    digest = hashlib.sha256()
    for block in bloecke:
        digest.update(block)
    return digest.hexdigest()


def sicherung_erstellen(datei):
    with verbinde_tagessummen() as db, db.transaction():
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        snapshot = db.execute("SELECT pg_export_snapshot()").fetchone()[0]
        with datei.open("xb") as archiv:
            subprocess.run(
                [*COMPOSE, "exec", "-T", "postgres", "pg_dump", *DATENBANK,
                 "--format=custom", "--no-owner", "--no-acl", f"--snapshot={snapshot}"],
                stdin=subprocess.DEVNULL, stdout=archiv, check=True, cwd=PROJEKT,
            )

        nachweis = {}
        for tabelle, sortierung in TABELLEN.items():
            vorhanden = db.execute("SELECT to_regclass(%s)", (f"public.{tabelle}",)).fetchone()[0]
            if vorhanden is None:
                continue
            anzahl = db.execute(f"SELECT count(*) FROM public.{tabelle}").fetchone()[0]
            with db.cursor().copy(kopierabfrage(tabelle, sortierung)) as kopie:
                nachweis[tabelle] = (anzahl, pruefsumme(kopie))

    if "tagessummen" not in nachweis or nachweis["tagessummen"][0] == 0:
        raise RuntimeError("Die Quelldatenbank enthält keine Tagessummen für den Wiederherstellungsnachweis.")
    return nachweis


def warte_auf_postgres(container):
    bis = time.monotonic() + 30
    while time.monotonic() < bis:
        # TCP antwortet erst nach Ende der Initialisierung durch den Docker-Entrypoint.
        bereit = subprocess.run(
            ["docker", "exec", container, "pg_isready", "-h", "127.0.0.1", *DATENBANK],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if bereit.returncode == 0:
            return
        time.sleep(0.5)
    raise RuntimeError("Das PostgreSQL im Testcontainer wurde nicht rechtzeitig bereit.")


def wiederherstellen_und_pruefen(datei, image, nachweis):
    container = kommandotext(
        "docker", "run", "--rm", "--detach", "--network", "none",
        "--name", f"eg-aa-restore-{uuid4().hex[:12]}",
        "--env", "POSTGRES_USER=eg_aa", "--env", "POSTGRES_DB=eg_aa",
        "--env", "POSTGRES_HOST_AUTH_METHOD=trust", image,
    )
    try:
        warte_auf_postgres(container)
        with datei.open("rb") as archiv:
            subprocess.run(
                ["docker", "exec", "-i", container, "pg_restore", *DATENBANK,
                 "--no-owner", "--no-acl", "--exit-on-error", "--single-transaction"],
                stdin=archiv, check=True,
            )

        psql = ("docker", "exec", container, "psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", *DATENBANK)
        for tabelle, (soll_anzahl, soll_hash) in nachweis.items():
            anzahl = int(kommandotext(*psql, "-c", f"SELECT count(*) FROM public.{tabelle}"))
            with subprocess.Popen(
                [*psql, "-c", kopierabfrage(tabelle, TABELLEN[tabelle])],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            ) as export:
                digest = pruefsumme(iter(lambda: export.stdout.read(1024 * 1024), b""))
                if export.wait() != 0:
                    raise RuntimeError(f"Datenvergleich konnte {tabelle} nicht lesen.")
            if (anzahl, digest) != (soll_anzahl, soll_hash):
                raise RuntimeError(f"Wiederhergestellte Tabelle {tabelle} weicht von der Sicherung ab.")
            print(f"{tabelle} · {anzahl} Zeilen · SHA-256 stimmt überein", flush=True)
    finally:
        kommandotext("docker", "stop", "--time", "5", container)


def main():
    load_dotenv(PROJEKT / ".env")
    if (os.getenv("EG_POSTGRES_HOST", "127.0.0.1"), os.getenv("EG_POSTGRES_PORT", "55432")) != (
        "127.0.0.1", "55432",
    ):
        raise RuntimeError("Der Prüflauf erwartet das lokale Compose-PostgreSQL auf 127.0.0.1:55432.")

    quelle = kommandotext(*COMPOSE, "ps", "-q", "postgres")
    if not quelle:
        raise RuntimeError("Bitte zuerst das lokale Compose-PostgreSQL starten.")
    image = kommandotext("docker", "inspect", "--format", "{{.Image}}", quelle)
    with tempfile.TemporaryDirectory(prefix="eg-aa-postgres-restore-") as verzeichnis:
        datei = Path(verzeichnis) / "eg-aa.dump"
        nachweis = sicherung_erstellen(datei)
        print(f"Sicherung erstellt · {datei.stat().st_size} Byte", flush=True)
        wiederherstellen_und_pruefen(datei, image, nachweis)
    print("Wiederherstellung geprüft. Testcontainer und temporäre Sicherung wurden entfernt.")


if __name__ == "__main__":
    main()

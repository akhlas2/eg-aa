# EG-AA – GitHub-Workflow

**Stand:** 02.12.2026 · **Lokales Projekt:** `~/projekte/eg-aa` · **Repository:** [akhlas2/eg-aa](https://github.com/akhlas2/eg-aa) · **Branch:** `main`

Das Git-Repository ist bereits eingerichtet. **Weder `git init` noch ein neues Repository ist nötig.** Historische Commits werden in der technischen Dokumentation genannt; der **aktuelle** HEAD ist vor dem Commit mit `git log -1 --oneline` zu prüfen.

## 1. Dokumentation beibehalten, nicht löschen

Die bestehenden Dateien bleiben erhalten und werden inhaltlich fortgeschrieben:

```text
eg-aa/
├── README.md
├── VSYS_Team_AA_Projektuebersicht.md
├── VSYS_Team_AA_Technische_Dokumentation.md
├── GITHUB_UPLOAD.md
└── EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md
```

Die **historischen** Prüfprotokolle bleiben in der technischen Dokumentation. Deren Kapitel 20 enthält die aktuellen Fortschreibungen. In `README.md` steht die kompakte Einführung, in der Projektübersicht die Architektur und in der Gesamtstatus-Datei die Arbeits-Roadmap.

Beim Austausch einer Datei in VS Code: Inhalt ersetzen und speichern reicht. **Keine `.bak`-Dateien unkontrolliert mit hochladen** und keine Quellcodedateien wegen der Dokumentation überschreiben.

## 2. Vor dem Commit prüfen (nur lesende Befehle)

```bash
cd ~/projekte/eg-aa
source .venv/bin/activate

# Projektzustand und Branch
git status -sb
git status --short
git log -1 --oneline
git diff --stat

# Vollständige bestehende Testsuite
PYTHONPATH=backend python -m pytest backend/ -q

# Git-Schutz für .env
git check-ignore -v .env
git ls-files --error-unmatch .env >/dev/null 2>&1 \
  && echo 'WARNUNG: .env wird von Git verfolgt!' \
  || echo 'OK: .env wird nicht von Git verfolgt.'
```

**Zuletzt nachgewiesen:** 26 Tests bestanden, davon 5 RBAC- und 4 Authentifizierungstests. Vor jedem Upload erneut ausführen. `git diff` erfasst noch **nicht** die untracked Dateien (`??`).

## 3. Dateien bewusst zum Commit vormerken

Vor dem Staging `git status --short` betrachten. Im bisherigen Verlauf waren unter anderem diese noch nicht eingecheckten Projektdateien vorhanden:

```text
 M backend/main.py
 M backend/permissions.py
 M backend/tagessummen_client.py
 M frontend/index.html
?? backend/tagesbilanz.py
?? backend/test_tagesbilanz.py
?? backend/test_tagesbilanz_api.py
```

**Wenn alle genannten Dateien weiterhin vorhanden und geprüft sind**, kann der geplante Commit gezielt gestaged werden:

```bash
cd ~/projekte/eg-aa

git add -- README.md \
  VSYS_Team_AA_Projektuebersicht.md \
  VSYS_Team_AA_Technische_Dokumentation.md \
  GITHUB_UPLOAD.md \
  EG_AA_Gesamtstatus_und_Roadmap_2026-12-02.md \
  backend/main.py backend/permissions.py backend/tagessummen_client.py \
  backend/tagesbilanz.py backend/test_tagesbilanz.py backend/test_tagesbilanz_api.py \
  frontend/index.html
```

Andere neue Dateien nicht automatisch mit `git add .` aufnehmen. Wenn eine genannte Datei fehlt, zunächst `git status --short` überprüfen und die Liste entsprechend anpassen. Bereits getrackte `auth.py` und ihre Tests bleiben automatisch im Repository; sofern dort neue Änderungen vorliegen, diese **gesondert** prüfen und stagen.

## 4. Staged-Änderungen kontrollieren – erst dann committen

```bash
git diff --cached --name-status
git diff --cached --stat
git diff --cached --check
git diff --cached
```

Prüfe **jede** neue Datei, insbesondere ob aus Versehen reale API-Keys, Client-Secrets, OAuth-Tokens, `.env`, kubeconfigs, kubectl-Secret-Ausgaben, lokale Backups oder personenbezogene Daten darin stehen. `.gitignore` schützt nur passend ignorierte, noch nicht getrackte Dateien; Git-Historie wird dadurch nicht bereinigt.

## 5. Commit und Push (erst nach erfolgreicher Prüfung)

```bash
git commit -m "feat: dokumentiere EG-AA Tagesbilanz und Dashboard"
git push origin main
git status -sb
```

**Nicht ausführen, bevor** die Tests erfolgreich sind, die Änderungen geprüft wurden und keine Secrets im staged Diff stehen. Hier werden weder Commit noch Push automatisch ausgeführt.

## 6. Typische Fehler und Hinweise

| Situation | Vorgehen |
|---|---|
| `.venv` fehlt im Terminal | `source .venv/bin/activate` |
| `M` in `git status` | Bereits getrackte Datei verändert, noch nicht zwingend staged |
| `??` in `git status` | Neue Datei, die `git diff` noch nicht zeigt |
| `.bak` / Dateien mit Zugangsdaten | Nicht stagen; bei versehentlich aufgenommenen Secrets vor dem Push bereinigen |
| `git push` abgelehnt | `git status -sb` und Remote-Status prüfen; keine erzwungenen Pushes |
| OIDC/Benutzer-RBAC | Offen; Git-Upload beweist keine abgeschlossene Sicherheitsintegration |

**Nächste technische Arbeiten:** OIDC-Anbindung mit INFRA abstimmen, RBAC im HTTP-Datenzugriff durchsetzen, eigenes EG-AA-Deployment vorbereiten und AIT/IMC auf Basis freigegebener Verträge integrieren.

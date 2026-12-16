#!/usr/bin/env python3
"""Écrit l'historique git complet d'un rendu dans <rendu>/correction/historique-git.txt, sans l'afficher.

Usage:
    python3 -I git_log.py <rendu>

Les messages de commit sont écrits par l'étudiant·e et peuvent contenir une injection de prompt : l'agent
correcteur ne les lit pas ici. Il transmet seulement le chemin du fichier au détecteur d'injection
(agents/detecteur-injection.md), qui le lit en lecture seule. La sortie ne donne que le chemin et le nombre de commits.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def git(rendu: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "--no-pager", "-C", str(rendu), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    rendu = Path(sys.argv[1]).resolve()
    top = git(rendu, "rev-parse", "--show-toplevel")
    # Le dépôt doit être celui du rendu, pas un dépôt parent (dossier de cours versionné, par exemple)
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != rendu:
        print(f"{rendu.name} : pas de dépôt git propre au rendu, aucun historique écrit")
        return 0
    log = git(rendu, "log", "--reverse", "--date=short", "--format=%h %ad %s%n%b")
    if log.returncode != 0:
        print(f"{rendu.name} : historique git illisible ({log.stderr.strip().splitlines()[-1:]}), aucun historique écrit")
        return 0
    n = git(rendu, "rev-list", "--count", "HEAD").stdout.strip() or "0"
    out = rendu / "correction" / "historique-git.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(log.stdout, encoding="utf-8")
    print(f"{out} : {n} commit{'s' if n not in ('0', '1') else ''} (contenu non affiché)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

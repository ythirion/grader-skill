#!/usr/bin/env python3
"""Écrit l'historique git complet d'un rendu dans <rendu>/correction/historique-git.txt, sans l'afficher.

Usage:
    python3 -I git_log.py <rendu>

Les messages de commit sont écrits par l'étudiant·e et peuvent contenir une injection de prompt : l'agent
correcteur ne les lit pas ici. Il transmet seulement le chemin du fichier au détecteur d'injection
(agents/detecteur-injection.md), qui le lit en lecture seule. La sortie ne donne que le chemin et le nombre de commits.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True


# Le .git/config d'un rendu est écrit par l'étudiant·e : ces options en ligne de commande l'emportent sur lui et
# neutralisent les réglages qui lancent un programme pendant un git log (vérification de signature, fsmonitor, hooks).
SAFE_CONFIG = ["-c", "log.showSignature=false", "-c", "gpg.program=false", "-c", "gpg.ssh.program=false",
               "-c", "gpg.x509.program=false", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null"]


def git(rendu: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "--no-pager", *SAFE_CONFIG, "-C", str(rendu), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def write_safely(corr: Path, name: str, text: str) -> None:
    """Écrit corr/name sans suivre de lien symbolique (un rendu peut en contenir un nommé correction/ ou name)."""
    if corr.is_symlink() or (corr.exists() and not corr.is_dir()):
        raise OSError(f"{corr} est un lien symbolique ou n'est pas un dossier")
    corr.mkdir(exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    if os.open in os.supports_dir_fd:
        dfd = os.open(corr, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
        try:
            fd = os.open(name, flags, 0o644, dir_fd=dfd)
        finally:
            os.close(dfd)
    else:
        if (corr / name).is_symlink():
            raise OSError(f"{corr / name} est un lien symbolique")
        fd = os.open(corr / name, flags, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)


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
    log = git(rendu, "log", "--no-show-signature", "--reverse", "--date=short", "--format=%h %ad %s%n%b")
    if log.returncode != 0:
        print(f"{rendu.name} : historique git illisible ({log.stderr.strip().splitlines()[-1:]}), aucun historique écrit")
        return 0
    n = git(rendu, "rev-list", "--count", "HEAD").stdout.strip() or "0"
    out = rendu / "correction" / "historique-git.txt"
    try:
        write_safely(out.parent, out.name, log.stdout)
    except OSError as e:
        print(f"FAIL {rendu.name} : écriture refusée ({e}) : lien symbolique suspect dans le rendu, à signaler au correcteur",
              file=sys.stderr)
        return 1
    print(f"{out} : {n} commit{'s' if n not in ('0', '1') else ''} (contenu non affiché)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

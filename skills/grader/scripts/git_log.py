#!/usr/bin/env python3
"""Écrit l'historique git complet d'un rendu dans <rendu>/correction/historique-git.txt, sans l'afficher.

Usage:
    python3 -I git_log.py <rendu>

Les messages de commit sont écrits par l'étudiant·e et peuvent contenir une injection de prompt : l'agent
correcteur ne les lit pas ici. Il transmet seulement le chemin du fichier au détecteur d'injection
(agents/detecteur-injection.md), qui le lit en lecture seule. La sortie ne donne que le chemin et le nombre de commits.

Le .git/config d'un rendu est lui aussi écrit par l'étudiant·e et peut faire lancer un programme à git
(vérification de signature, fetch paresseux d'un clone partiel, fsmonitor…). Git n'est donc jamais lancé dans le
dépôt du rendu : il lit ses objets depuis un dépôt temporaire vide (alternates), avec une configuration neutre.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def plain_file(p: Path) -> bool:
    return p.is_file() and not p.is_symlink()


def objects_outside(gitdir: Path, rendu: Path) -> bool:
    """Vrai si la base d'objets peut lire hors du rendu : lien symbolique (dossier ou fichier), ou alternates."""
    objects = gitdir / "objects"
    if objects.is_symlink() or not objects.resolve().is_relative_to(rendu):
        return True
    info = objects / "info"
    if (info / "alternates").exists() or (info / "http-alternates").exists():
        return True
    for root, dirs, files in os.walk(objects, followlinks=False):
        if any(os.path.islink(os.path.join(root, n)) for n in dirs + files):
            return True
    return False


def head_of(gitdir: Path) -> str | None:
    """Commit pointé par HEAD, lu dans les fichiers du dépôt sans lancer git (None si introuvable)."""
    if not plain_file(gitdir / "HEAD"):
        return None
    head = (gitdir / "HEAD").read_text(encoding="utf-8", errors="replace").strip()
    if SHA.fullmatch(head):
        return head
    m = re.fullmatch(r"ref: (refs/[\w./-]+)", head)
    if not m or ".." in m.group(1):
        return None
    ref = m.group(1)
    if plain_file(gitdir / ref):
        sha = (gitdir / ref).read_text(encoding="utf-8", errors="replace").strip()
        return sha if SHA.fullmatch(sha) else None
    if plain_file(gitdir / "packed-refs"):
        for line in (gitdir / "packed-refs").read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref and SHA.fullmatch(parts[0]):
                return parts[0]
    return None


def sandbox_git(gitdir: Path, head: str) -> tuple[subprocess.CompletedProcess, str]:
    """git log et nombre de commits, lancés dans un dépôt temporaire qui emprunte les objets du rendu."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
               "LC_ALL": "C.UTF-8"}
        repo = Path(tmp) / "repo.git"

        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "--no-pager", f"--git-dir={repo}", *args], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", env=env, cwd=tmp)

        subprocess.run(["git", "init", "-q", "--bare", str(repo)], check=True, capture_output=True, env=env, cwd=tmp)
        (repo / "objects" / "info" / "alternates").write_text(str((gitdir / "objects").resolve()) + "\n", encoding="utf-8")
        if plain_file(gitdir / "shallow"):  # clone superficiel : les commits de bordure n'ont pas de parent disponible
            shallow = [l for l in (gitdir / "shallow").read_text(encoding="utf-8").split() if SHA.fullmatch(l)]
            (repo / "shallow").write_text("".join(s + "\n" for s in shallow), encoding="utf-8")
        log = git("log", "--reverse", "--date=short", "--format=%h %ad %s%n%b", head)
        n = git("rev-list", "--count", head).stdout.strip() if log.returncode == 0 else "0"
        return log, n or "0"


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
    gitdir = rendu / ".git"
    # Seul un dossier .git propre au rendu est lu : ni lien symbolique, ni fichier "gitdir:", ni dépôt parent
    if gitdir.is_symlink() or not gitdir.is_dir() or not (gitdir / "objects").is_dir():
        print(f"{rendu.name} : pas de dépôt git propre au rendu, aucun historique écrit")
        return 0
    # Les objets lus doivent être ceux du rendu : sinon un rendu pourrait faire écrire l'historique d'un autre
    if objects_outside(gitdir, rendu):
        print(f"{rendu.name} : objets hors du rendu (lien symbolique ou alternates), aucun historique écrit : à signaler au correcteur")
        return 0
    head = head_of(gitdir)
    if not head:
        print(f"{rendu.name} : HEAD illisible ou dépôt vide, aucun historique écrit")
        return 0
    log, n = sandbox_git(gitdir, head)
    if log.returncode != 0:
        print(f"{rendu.name} : historique git illisible ({log.stderr.strip().splitlines()[-1:]}), aucun historique écrit")
        return 0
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

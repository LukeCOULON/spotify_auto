"""GitHub update helper for spotify_auto."""

import subprocess
from pathlib import Path

from config import load_config


PROJECT_DIR = Path(__file__).resolve().parent


def git(*args, timeout=20):
    return subprocess.run(
        ["git", "-C", str(PROJECT_DIR), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def is_available() -> bool:
    if not (PROJECT_DIR / ".git").is_dir():
        return False
    try:
        return git("rev-parse", "--is-inside-work-tree").returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def update_status() -> tuple[str, str]:
    if not is_available():
        return "indisponible", "Ce dossier n'est pas un dépôt Git."

    try:
        tracked_changes = git("status", "--porcelain", "--untracked-files=no")
        if tracked_changes.returncode != 0:
            return "erreur", tracked_changes.stderr.strip() or "Impossible de lire l'état Git."
        if tracked_changes.stdout.strip():
            return "bloqué", "Modifications locales détectées : elles doivent être sauvegardées ou annulées."

        branch_result = git("branch", "--show-current")
        branch = branch_result.stdout.strip()
        if not branch:
            return "bloqué", "Impossible de mettre à jour un dépôt détaché."

        fetch_result = git("fetch", "--prune", "origin", branch)
        if fetch_result.returncode != 0:
            return "erreur", fetch_result.stderr.strip() or "Échec de la récupération depuis GitHub."

        remote = f"origin/{branch}"
        counts = git("rev-list", "--left-right", "--count", f"HEAD...{remote}")
        if counts.returncode != 0:
            return "erreur", counts.stderr.strip() or f"Référence distante introuvable : {remote}"

        ahead, behind = (int(part) for part in counts.stdout.split())
        if ahead:
            return "divergé", f"Le dépôt local contient {ahead} commit(s) absent(s) de GitHub."
        if behind == 0:
            return "à jour", "Le code est à jour."
        return "disponible", f"{behind} mise(s) à jour disponible(s)."
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return "erreur", "Impossible de contacter GitHub ou Git n'est pas disponible."


def check_available() -> tuple[bool, str]:
    status, message = update_status()
    if status == "disponible":
        return True, message
    return False, message


def update_now() -> tuple[bool, str]:
    status, message = update_status()
    if status != "disponible":
        if status == "à jour":
            return False, message
        return False, message

    try:
        branch_result = git("branch", "--show-current")
        branch = branch_result.stdout.strip()
        result = git("merge", "--ff-only", f"origin/{branch}")
        if result.returncode == 0:
            return True, "Mise à jour installée. Le programme va redémarrer."
        return False, result.stderr.strip() or "La mise à jour n'a pas pu être appliquée."
    except (OSError, subprocess.TimeoutExpired):
        return False, "La mise à jour n'a pas pu être appliquée."


def auto_update() -> tuple[bool, str]:
    if not bool(load_config().get("auto_update", True)):
        return False, "Mise à jour automatique désactivée."
    return update_now()

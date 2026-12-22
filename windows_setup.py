#!/usr/bin/env python3
"""Install spotify_auto on Windows 10/11."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

PROJECT_DIR = Path(__file__).resolve().parent
VENV_DIR = PROJECT_DIR / ".venv"
APP_SCRIPT = PROJECT_DIR / "spotify_auto.pyw"
STARTUP_DIR = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
DESKTOP_DIR = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
SHORTCUT_NAME = "spotify_auto by coulon luke.lnk"

WINDOWS_REQUIREMENTS = (
    "psutil>=5.9",
    "filelock>=3.12",
    "pystray>=0.19",
    "Pillow>=9",
    "winrt-Windows.Foundation",
    "winrt-Windows.Foundation.Collections",
    "winrt-Windows.Media.Control",
)


def step(message):
    print(f"\n[>] {message}", flush=True)


def done(message):
    print(f"[OK] {message}", flush=True)


def create_shortcut(destination: Path, pythonw: Path):
    """Create a Windows .lnk shortcut using the built-in PowerShell COM API."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    powershell = r"""
$ErrorActionPreference = 'Stop'
$ws = New-Object -ComObject WScript.Shell
$shortcut = $ws.CreateShortcut($env:SPOTIFY_AUTO_SHORTCUT)
$shortcut.TargetPath = $env:SPOTIFY_AUTO_PYTHON
$shortcut.Arguments = '"' + $env:SPOTIFY_AUTO_SCRIPT + '"'
$shortcut.WorkingDirectory = $env:SPOTIFY_AUTO_DIR
$shortcut.Description = 'spotify_auto by coulon luke'
$shortcut.Save()
"""
    import base64

    env = os.environ.copy()
    env["SPOTIFY_AUTO_SHORTCUT"] = str(destination)
    env["SPOTIFY_AUTO_PYTHON"] = str(pythonw)
    env["SPOTIFY_AUTO_SCRIPT"] = str(APP_SCRIPT)
    env["SPOTIFY_AUTO_DIR"] = str(PROJECT_DIR)
    encoded = base64.b64encode(powershell.encode("utf-16le")).decode("ascii")
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-EncodedCommand",
            encoded,
        ],
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
    )


def install_dependencies(python: Path):
    step("Installation des dépendances Python")
    subprocess.run(
        [str(python), "-m", "pip", "install", "--upgrade", "pip"],
        check=True,
    )
    subprocess.run(
        [str(python), "-m", "pip", "install", *WINDOWS_REQUIREMENTS],
        check=True,
    )
    done("Dépendances Python installées")


def main():
    parser = argparse.ArgumentParser(
        description="Installe spotify_auto sous Windows 10/11."
    )
    parser.add_argument(
        "--no-autostart",
        action="store_true",
        help="Ne pas lancer automatiquement spotify_auto à l'ouverture de session.",
    )
    parser.add_argument(
        "--no-launch",
        action="store_true",
        help="Installer sans démarrer spotify_auto immédiatement.",
    )
    args = parser.parse_args()

    print("=" * 62)
    print("  spotify_auto by coulon luke — Installation Windows")
    print("=" * 62)

    if os.name != "nt":
        raise RuntimeError("Ce programme d'installation est réservé à Windows.")
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 ou plus récent est nécessaire.")
    if not APP_SCRIPT.is_file():
        raise FileNotFoundError(f"Fichier introuvable : {APP_SCRIPT}")

    step("Création de l'environnement virtuel")
    if not VENV_DIR.exists():
        venv.EnvBuilder(with_pip=True).create(VENV_DIR)
    python = VENV_DIR / "Scripts" / "python.exe"
    pythonw = VENV_DIR / "Scripts" / "pythonw.exe"
    if not python.is_file():
        raise RuntimeError(f"Interpréteur Python introuvable : {python}")
    if not pythonw.is_file():
        pythonw = python
    done(str(VENV_DIR))

    install_dependencies(python)

    step("Création du raccourci sur le Bureau")
    create_shortcut(DESKTOP_DIR / SHORTCUT_NAME, pythonw)
    done(str(DESKTOP_DIR / SHORTCUT_NAME))

    if not args.no_autostart:
        step("Configuration du démarrage à l'ouverture de session")
        create_shortcut(STARTUP_DIR / SHORTCUT_NAME, pythonw)
        done(str(STARTUP_DIR / SHORTCUT_NAME))

    if not args.no_launch:
        step("Lancement de spotify_auto")
        subprocess.Popen(
            [str(pythonw), str(APP_SCRIPT)],
            cwd=str(PROJECT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        done("spotify_auto a été lancé en arrière-plan.")

    print("\nInstallation terminée.")
    print("Utilisez l'icône de la zone de notification pour contrôler Spotify.")
    print("Pour arrêter le compagnon : python spotify_auto_cli.py stop")


if __name__ == "__main__":
    try:
        raise SystemExit(main() or 0)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"\n[ERREUR] Installation interrompue : {exc}", file=sys.stderr)
        raise SystemExit(1)

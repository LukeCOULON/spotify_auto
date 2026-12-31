#!/usr/bin/env python3
"""Desinstalle spotify_auto sous Linux et Windows."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys


PROJECT_DIR = Path(__file__).resolve().parent
VENV_DIR = PROJECT_DIR / ".venv"


def step(message):
    print(f"\n[>] {message}", flush=True)


def done(message):
    print(f"[OK] {message}", flush=True)


def remove_path(path):
    try:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
        return True
    except OSError as exc:
        print(f"[ERREUR] Impossible de supprimer {path} : {exc}", file=sys.stderr)
        return False


def stop_application():
    if os.name == "nt":
        python = VENV_DIR / "Scripts" / "python.exe"
    else:
        python = VENV_DIR / "bin" / "python"

    if python.is_file():
        try:
            subprocess.run(
                [str(python), str(PROJECT_DIR / "cli.py"), "stop"],
                cwd=str(PROJECT_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass

        code = (
            "import os, psutil, sys\n"
            "root = os.path.normcase(sys.argv[1])\n"
            "parent_pid = int(sys.argv[2])\n"
            "for process in psutil.process_iter(['pid', 'cmdline']):\n"
            "    try:\n"
            "        if process.info['pid'] in (os.getpid(), parent_pid):\n"
            "            continue\n"
            "        cmdline = ' '.join(process.info.get('cmdline') or [])\n"
            "        if os.name == 'nt':\n"
            "            cmdline = os.path.normcase(cmdline)\n"
            "        if root in cmdline:\n"
            "            process.terminate()\n"
            "    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):\n"
            "        pass\n"
        )
        try:
            subprocess.run(
                [str(python), "-c", code, str(PROJECT_DIR), str(os.getpid())],
                timeout=20,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    elif os.name != "nt":
        for cmdline_file in Path("/proc").glob("[0-9]*"):
            try:
                if int(cmdline_file.name) == os.getpid():
                    continue
                cmdline = (cmdline_file / "cmdline").read_bytes().replace(b"\0", b" ")
                if str(PROJECT_DIR).encode() in cmdline:
                    os.kill(int(cmdline_file.name), 15)
            except (OSError, ValueError):
                pass


def schedule_venv_removal():
    venv_path = str(VENV_DIR).replace("'", "''")
    command = (
        f"$targetPid = {os.getpid()}; "
        "while (Get-Process -Id $targetPid -ErrorAction SilentlyContinue) { "
        "Start-Sleep -Milliseconds 500 }; "
        f"Remove-Item -LiteralPath '{venv_path}' -Recurse -Force "
        "-ErrorAction SilentlyContinue"
    )
    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            command,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def running_from_venv():
    try:
        return Path(sys.executable).resolve().is_relative_to(VENV_DIR.resolve())
    except OSError:
        return False


def uninstall_linux(keep_config):
    data_dir = Path(
        os.environ.get("XDG_DATA_HOME")
        or Path.home() / ".local/share"
    ).expanduser()
    config_dir = Path(
        os.environ.get("XDG_CONFIG_HOME")
        or Path.home() / ".config"
    ).expanduser()

    paths = (
        data_dir / "applications/spotify-auto.desktop",
        data_dir / "icons/hicolor/64x64/apps/spotify-auto.png",
        Path.home() / ".local/bin/spotify_auto",
        config_dir / "autostart/spotify-auto.desktop",
    )
    if not keep_config:
        paths += (Path.home() / ".local/share/auto-spotify",)
    for path in paths:
        step(f"Suppression de {path}")
        remove_path(path)

    for executable in ("kbuildsycoca6", "kbuildsycoca5"):
        command = shutil.which(executable)
        if command:
            try:
                subprocess.run(
                    [command, "--noincremental"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
            break


def uninstall_windows(keep_config):
    appdata = Path(
        os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming"))
    ).expanduser()
    localappdata = Path(
        os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))
    ).expanduser()
    shortcut_name = "spotify auto - by ARLU.lnk"

    paths = (
        Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / shortcut_name,
        appdata / "Microsoft/Windows/Start Menu/Programs" / shortcut_name,
        appdata / "Microsoft/Windows/Start Menu/Programs/Startup" / shortcut_name,
    )
    if not keep_config:
        paths += (localappdata / "AutoSpotify", localappdata / "auto-spotify")
    for path in paths:
        step(f"Suppression de {path}")
        remove_path(path)


def main():
    parser = argparse.ArgumentParser(
        description="Desinstalle spotify_auto et retire ses raccourcis."
    )
    parser.add_argument(
        "--keep-config",
        action="store_true",
        help="Conserver les paramètres et les journaux.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Ne pas demander de confirmation.",
    )
    args = parser.parse_args()

    print("\n=== Désinstallation de spotify_auto ===")
    if not args.yes:
        try:
            response = input("Continuer ? [o/N] ").strip().lower()
        except EOFError:
            response = ""
        if response not in {"o", "oui", "y", "yes"}:
            print("Désinstallation annulée.")
            return 0

    step("Arrêt de spotify_auto")
    stop_application()

    if platform.system() == "Windows" or os.name == "nt":
        uninstall_windows(args.keep_config)
    elif platform.system() == "Linux":
        uninstall_linux(args.keep_config)
    else:
        raise RuntimeError("Ce désinstalleur prend en charge Linux et Windows.")

    if not args.keep_config:
        if platform.system() == "Windows" or os.name == "nt":
            localappdata = Path(
                os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))
            ).expanduser()
            remove_path(localappdata / "AutoSpotify")
            remove_path(localappdata / "auto-spotify")
        else:
            remove_path(Path.home() / ".local/share/auto-spotify")

    step("Suppression de l'environnement virtuel")
    if os.name == "nt" and running_from_venv():
        try:
            schedule_venv_removal()
            done("La suppression de l'environnement virtuel est planifiée.")
        except OSError as exc:
            print(f"[ERREUR] Impossible de planifier la suppression du .venv : {exc}", file=sys.stderr)
            return 1
    else:
        remove_path(VENV_DIR)

    done("Désinstallation terminée.")
    print("Le dépôt du projet a été conservé.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        raise SystemExit(1)
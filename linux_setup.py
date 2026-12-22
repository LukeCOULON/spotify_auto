#!/usr/bin/env python3
"""Install and launch spotify_auto on supported Linux desktops."""

import argparse
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
import venv


PROJECT_DIR = Path(__file__).resolve().parent
VENV_DIR = PROJECT_DIR / ".venv"
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share").expanduser()
DESKTOP_FILE = DATA_DIR / "applications/spotify-auto.desktop"
ICON_FILE = DATA_DIR / "icons/hicolor/64x64/apps/spotify-auto.png"
COMMAND_FILE = Path.home() / ".local/bin/spotify_auto"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config").expanduser()
AUTOSTART_FILE = CONFIG_DIR / "autostart/spotify-auto.desktop"

COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
GREEN = "\033[38;5;48m" if COLOR else ""
BLUE = "\033[38;5;39m" if COLOR else ""
RED = "\033[31m" if COLOR else ""
DIM = "\033[2m" if COLOR else ""
RESET = "\033[0m" if COLOR else ""


def banner():
    print(
        f"\n{GREEN}╭──────────────────────────────────────────────────────────╮{RESET}\n"
        f"{GREEN}│{RESET}  ●  spotify_auto by coulon luke                        {GREEN}│{RESET}\n"
        f"{GREEN}│{RESET}  Installation Linux                                     {GREEN}│{RESET}\n"
        f"{GREEN}╰──────────────────────────────────────────────────────────╯{RESET}\n"
    )


def step(message):
    print(f"{BLUE}  ◆ {message}{RESET}", flush=True)


def done(message):
    print(f"{GREEN}  ✓ {message}{RESET}", flush=True)


def distro_manager():
    release = Path("/etc/os-release")
    if not release.is_file():
        raise RuntimeError("Impossible de reconnaître la distribution Linux.")
    fields = {}
    for line in release.read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            fields[key] = value.strip().strip('"')
    names = {fields.get("ID", ""), *fields.get("ID_LIKE", "").split()}
    if names & {"arch", "cachyos"}:
        return "pacman"
    if names & {"debian", "ubuntu"}:
        return "apt-get"
    raise RuntimeError("Distribution non prise en charge : installez Python, playerctl et GTK/AppIndicator manuellement.")


def module_available(code):
    return subprocess.run(
        [sys.executable, "-c", code],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    ).returncode == 0


def system_packages(manager):
    packages = []
    if not shutil.which("playerctl"):
        packages.append("playerctl")
    if manager == "apt-get" and not module_available("import ensurepip"):
        packages.append("python3-venv")
    gtk_check = (
        'import gi; gi.require_version("Gtk", "3.0"); '
        'from gi.repository import Gtk; '
        'gi.require_version("AyatanaAppIndicator3", "0.1"); '
        'from gi.repository import AyatanaAppIndicator3'
    )
    if not module_available(gtk_check):
        if manager == "pacman":
            packages.extend(("python-gobject", "gtk3", "libayatana-appindicator"))
        else:
            packages.extend(("python3-gi", "gir1.2-gtk-3.0", "gir1.2-ayatanaappindicator3-0.1"))
    return packages


def install_packages(manager, packages):
    if not packages:
        done("playerctl et GTK/AppIndicator sont disponibles")
        return
    step("Installation des paquets système : " + ", ".join(packages))
    if os.geteuid() == 0:
        privilege = []
    elif shutil.which("sudo"):
        privilege = ["sudo"]
    else:
        raise RuntimeError("sudo est nécessaire pour installer les paquets système.")
    if manager == "pacman":
        subprocess.run([*privilege, "pacman", "-S", "--needed", "--noconfirm", *packages], check=True)
    else:
        subprocess.run([*privilege, "apt-get", "update"], check=True)
        subprocess.run([*privilege, "apt-get", "install", "-y", *packages], check=True)


def desktop_quote(path):
    value = str(path)
    for old, new in (("\\", "\\\\"), ('"', '\\"'), ("$", "\\$"), ("`", "\\`")):
        value = value.replace(old, new)
    return f'"{value}"'


def create_command(python):
    step("Création de la commande spotify_auto")
    COMMAND_FILE.parent.mkdir(parents=True, exist_ok=True)
    command = f"#!/bin/sh\nexec {shlex.quote(str(python))} {shlex.quote(str(PROJECT_DIR / 'spotify_auto_cli.py'))} \"$@\"\n"
    COMMAND_FILE.write_text(command, encoding="utf-8")
    COMMAND_FILE.chmod(0o755)
    done(str(COMMAND_FILE))


def create_shortcut(command_file, python):
    step("Création de l’icône et du raccourci")
    ICON_FILE.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
    icon_code = '''
import sys
from PIL import Image, ImageDraw
image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)
draw.ellipse((3, 3, 61, 61), fill="#1ed760", outline="#0d6330", width=2)
for box, width in [((14, 19, 51, 35), 4), ((17, 29, 49, 43), 4), ((20, 39, 46, 50), 3)]:
    draw.arc(box, 195, 335, fill="#102318", width=width)
image.save(sys.argv[1])
'''
    subprocess.run([str(python), "-c", icon_code, str(ICON_FILE)], check=True)
    entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=spotify_auto by coulon luke\n"
        "Comment=Compagnon Spotify et contrôle des morceaux\n"
        f"Exec={desktop_quote(command_file)} start\n"
        f"TryExec={desktop_quote(command_file)}\n"
        f"Icon={ICON_FILE}\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Audio;\n"
        "StartupNotify=true\n"
    )
    DESKTOP_FILE.write_text(entry, encoding="utf-8")
    DESKTOP_FILE.chmod(0o644)
    AUTOSTART_FILE.write_text(entry, encoding="utf-8")
    AUTOSTART_FILE.chmod(0o644)
    done(f"Raccourci créé : {DESKTOP_FILE}")
    done(f"Démarrage à la connexion configuré : {AUTOSTART_FILE}")


def main():
    parser = argparse.ArgumentParser(description="Installe spotify_auto sous Linux et lance le client.")
    parser.add_argument("--no-launch", action="store_true", help="Installer sans démarrer le client")
    args = parser.parse_args()
    banner()
    if platform.system() != "Linux":
        raise RuntimeError("Ce programme d’installation est réservé à Linux.")
    step("Vérification des paquets système")
    manager = distro_manager()
    install_packages(manager, system_packages(manager))

    step("Création de l’environnement virtuel")
    venv.EnvBuilder(system_site_packages=True, with_pip=True, symlinks=True).create(VENV_DIR)
    python = VENV_DIR / "bin/python"
    done(str(VENV_DIR))

    step("Installation des dépendances Python")
    subprocess.run([str(python), "-m", "pip", "install", "-r", str(PROJECT_DIR / "requirements-linux.txt")], check=True)
    done("psutil, pystray et Pillow installés")
    create_command(python)
    create_shortcut(COMMAND_FILE, python)

    if args.no_launch:
        done("Installation terminée. Lancez spotify_auto depuis le menu des applications.")
        return 0
    step("Lancement du client en arrière-plan")
    subprocess.run([str(COMMAND_FILE), "start"], check=True)
    done("Utilisez spotify_auto stop pour arrêter le client.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"{RED}  ✗ Installation interrompue : {exc}{RESET}", file=sys.stderr)
        sys.exit(1)

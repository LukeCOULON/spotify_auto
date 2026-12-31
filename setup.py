#!/usr/bin/env python3
"""Install and launch spotify_auto on Linux and Windows."""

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


def color_enabled():
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ:
        return False
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetStdHandle.argtypes = [ctypes.c_ulong]
        kernel32.GetStdHandle.restype = ctypes.c_void_p
        kernel32.GetConsoleMode.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_ulong),
        ]
        kernel32.GetConsoleMode.restype = ctypes.c_int
        kernel32.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        kernel32.SetConsoleMode.restype = ctypes.c_int
        handle = kernel32.GetStdHandle(ctypes.c_ulong(-11).value)
        if not handle:
            return False
        mode = ctypes.c_ulong()
        return bool(
            kernel32.GetConsoleMode(handle, ctypes.byref(mode))
            and kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        )
    except (AttributeError, OSError):
        return False


COLOR = color_enabled()
GREEN = "\033[38;5;48m" if COLOR else ""
BLUE = "\033[38;5;39m" if COLOR else ""
RED = "\033[31m" if COLOR else ""
DIM = "\033[2m" if COLOR else ""
CYAN = "\033[36m" if COLOR else ""
BOLD = "\033[1m" if COLOR else ""
RESET = "\033[0m" if COLOR else ""
STEP_NUMBER = 0
INSTALL_PLATFORM = "INSTALLATION"


def clear_screen():
    if not sys.stdout.isatty():
        return False
    if os.name == "nt" and not COLOR:
        subprocess.run(["cmd.exe", "/c", "cls"], check=True)
    else:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()
    return True


def print_banner():
    line = "=" * 58
    print(
        f"\n{CYAN}{BOLD}{line}{RESET}\n"
        f"  SPOTIFY AUTO  |  {INSTALL_PLATFORM}\n"
        f"  by ARLU\n"
        f"{CYAN}{BOLD}{line}{RESET}\n"
    )


def banner(platform_name):
    global INSTALL_PLATFORM
    INSTALL_PLATFORM = f"INSTALLATION {platform_name.upper()}"
    clear_screen()
    print_banner()


def step(message):
    global STEP_NUMBER
    STEP_NUMBER += 1
    if clear_screen():
        print_banner()
    print(f"\n{BLUE}{BOLD}  {STEP_NUMBER:02d}  >  {message}{RESET}", flush=True)


def done(message):
    print(f"{GREEN}      [OK] {message}{RESET}", flush=True)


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
    if not module_available("import tkinter"):
        packages.append("tk" if manager == "pacman" else "python3-tk")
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


def refresh_desktop_cache():
    for executable in ("kbuildsycoca6", "kbuildsycoca5"):
        command = shutil.which(executable)
        if not command:
            continue
        try:
            subprocess.run(
                [command, "--noincremental"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            return
        except (OSError, subprocess.TimeoutExpired):
            pass


def create_command(python):
    step("Création de la commande spotify_auto")
    COMMAND_FILE.parent.mkdir(parents=True, exist_ok=True)
    command = f"#!/bin/sh\nexec {shlex.quote(str(python))} {shlex.quote(str(PROJECT_DIR / 'cli.py'))} \"$@\"\n"
    COMMAND_FILE.write_text(command, encoding="utf-8")
    COMMAND_FILE.chmod(0o755)
    done(str(COMMAND_FILE))


def create_linux_shortcut(command_file, python, configure_autostart=True):
    step("Création de l’icône et du raccourci")
    ICON_FILE.parent.mkdir(parents=True, exist_ok=True)
    DESKTOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    if configure_autostart:
        AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
    source_icon = PROJECT_DIR / "Spotify_icon-icons.com_66783.png"
    icon_code = '''
import sys
from PIL import Image, ImageDraw
source, destination = sys.argv[1], sys.argv[2]
try:
    image = Image.open(source).convert("RGBA")
    image = image.resize((64, 64), getattr(Image, "Resampling", Image).LANCZOS)
except Exception:
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((3, 3, 61, 61), fill="#1ed760", outline="#0d6330", width=2)
    for box, width in [((14, 19, 51, 35), 4), ((17, 29, 49, 43), 4), ((20, 39, 46, 50), 3)]:
        draw.arc(box, 195, 335, fill="#102318", width=width)
image.save(destination)
'''
    subprocess.run(
        [str(python), "-c", icon_code, str(source_icon), str(ICON_FILE)],
        check=True,
    )
    gui_script = PROJECT_DIR / "gui.py"
    app_entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=spotify auto — by ARLU\n"
        "Comment=Interface graphique de gestion spotify_auto — by ARLU\n"
        f"Exec={desktop_quote(python)} {desktop_quote(gui_script)}\n"
        f"TryExec={python}\n"
        f"Icon={ICON_FILE}\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Audio;\n"
        "StartupNotify=true\n"
    )
    DESKTOP_FILE.write_text(app_entry, encoding="utf-8")
    DESKTOP_FILE.chmod(0o644)
    if configure_autostart:
        autostart_entry = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Version=1.0\n"
            "Name=spotify_auto companion — by ARLU\n"
            "Comment=Démarrage du compagnon spotify_auto — by ARLU\n"
            f"Exec={desktop_quote(command_file)} start\n"
            f"TryExec={command_file}\n"
            "Terminal=false\n"
            "Hidden=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        AUTOSTART_FILE.write_text(autostart_entry, encoding="utf-8")
        AUTOSTART_FILE.chmod(0o644)
    refresh_desktop_cache()
    done(f"Raccourci créé : {DESKTOP_FILE}")
    if configure_autostart:
        done(f"Démarrage à la connexion configuré : {AUTOSTART_FILE}")


def setup_linux_main():
    parser = argparse.ArgumentParser(description="Installe spotify_auto sous Linux et lance le client.")
    parser.add_argument("--no-launch", action="store_true", help="Installer sans démarrer le client")
    args = parser.parse_args()
    banner("Linux")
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
    create_linux_shortcut(COMMAND_FILE, python)

    if args.no_launch:
        done("Installation terminée. Lancez spotify_auto depuis le menu des applications.")
        return 0
    step("Lancement de l'application graphique")
    subprocess.Popen(
        [str(python), str(PROJECT_DIR / "gui.py")],
        cwd=str(PROJECT_DIR),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    done("Interface graphique spotify_auto lancée.")
    return 0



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
GUI_SCRIPT = PROJECT_DIR / "gui.py"
STARTUP_DIR = Path(os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming"))) / "Microsoft/Windows/Start Menu/Programs/Startup"
DESKTOP_DIR = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
PROGRAMS_DIR = Path(os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming"))) / "Microsoft/Windows/Start Menu/Programs"
SHORTCUT_NAME = "spotify auto - by ARLU.lnk"

WINDOWS_REQUIREMENTS = (
    "psutil>=5.9",
    "filelock>=3.12",
    "pystray>=0.19",
    "Pillow>=9",
    "customtkinter>=5.2.2",
    "winrt-Windows.Foundation",
    "winrt-Windows.Foundation.Collections",
    "winrt-Windows.Media.Control",
)


def create_windows_shortcut(destination: Path, pythonw: Path, script: Path = GUI_SCRIPT):
    """Create a Windows .lnk shortcut using the built-in PowerShell COM API."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_icon = PROJECT_DIR / "Spotify_icon-icons.com_66783.png"
    icon_file = PROJECT_DIR / "Spotify_icon-icons.com_66783.ico"
    icon_code = """
import sys
from PIL import Image
source, destination = sys.argv[1], sys.argv[2]
image = Image.open(source).convert("RGBA")
image.save(destination, format="ICO", sizes=((256, 256), (64, 64), (32, 32), (16, 16)))
"""
    subprocess.run(
        [str(pythonw), "-c", icon_code, str(source_icon), str(icon_file)],
        check=True,
    )
    powershell = r"""
$ErrorActionPreference = 'Stop'
$ws = New-Object -ComObject WScript.Shell
$shortcut = $ws.CreateShortcut($env:SPOTIFY_AUTO_SHORTCUT)
$shortcut.TargetPath = $env:SPOTIFY_AUTO_PYTHON
$shortcut.Arguments = '"' + $env:SPOTIFY_AUTO_SCRIPT + '"'
$shortcut.WorkingDirectory = $env:SPOTIFY_AUTO_DIR
$shortcut.IconLocation = $env:SPOTIFY_AUTO_ICON
$shortcut.Description = 'spotify_auto - by ARLU'
$shortcut.Save()
"""
    import base64

    env = os.environ.copy()
    env["SPOTIFY_AUTO_SHORTCUT"] = str(destination)
    env["SPOTIFY_AUTO_PYTHON"] = str(pythonw)
    env["SPOTIFY_AUTO_SCRIPT"] = str(script)
    env["SPOTIFY_AUTO_DIR"] = str(PROJECT_DIR)
    env["SPOTIFY_AUTO_ICON"] = str(icon_file)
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
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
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


def setup_windows_main():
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

    banner("Windows")

    if os.name != "nt":
        raise RuntimeError("Ce programme d'installation est réservé à Windows.")
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 ou plus récent est nécessaire.")
    for script in (GUI_SCRIPT, APP_SCRIPT):
        if not script.is_file():
            raise FileNotFoundError(f"Fichier introuvable : {script}")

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
    create_windows_shortcut(DESKTOP_DIR / SHORTCUT_NAME, pythonw)
    done(str(DESKTOP_DIR / SHORTCUT_NAME))

    step("Ajout au menu Démarrer")
    create_windows_shortcut(PROGRAMS_DIR / SHORTCUT_NAME, pythonw)
    done(str(PROGRAMS_DIR / SHORTCUT_NAME))

    if not args.no_autostart:
        step("Configuration du démarrage à l'ouverture de session")
        create_windows_shortcut(STARTUP_DIR / SHORTCUT_NAME, pythonw, APP_SCRIPT)
        done(str(STARTUP_DIR / SHORTCUT_NAME))

    if not args.no_launch:
        step("Lancement de l'interface graphique spotify_auto")
        subprocess.Popen(
            [str(pythonw), str(GUI_SCRIPT)],
            cwd=str(PROJECT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        done("spotify_auto a été lancé en arrière-plan.")

    done("Installation terminée.")
    print("  Lancez spotify_auto depuis le menu Démarrer ou le Bureau.")
    print("  Pour arrêter le compagnon : python cli.py stop")




if __name__ == "__main__":
    import os
    if os.name == "nt":
        raise SystemExit(setup_windows_main() or 0)
    raise SystemExit(setup_linux_main() or 0)

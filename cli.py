from __future__ import annotations

#!/usr/bin/env python3
"""Cross-platform start and stop controller for spotify_auto."""

import argparse
import importlib.util
import json
import os
import platform
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from config import (
    DEFAULTS,
    DESCRIPTIONS,
    coerce_value,
    config_file,
    load_config,
    save_config,
)
from error_log import append_error
from updater import auto_update, check_available, update_now, update_status


PROJECT_DIR = Path(__file__).resolve().parent
APP_SCRIPT = PROJECT_DIR / "spotify_auto.pyw"

# Use the current Python interpreter on Windows.
# Use the project virtual environment on Linux.
if os.name == "nt":
    PYTHON = Path(sys.executable)
else:
    PYTHON = PROJECT_DIR / ".venv/bin/python"


def current_running_pid():
    from core import running_pid

    return running_pid()


def module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def check_python_import(code: str) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if result.returncode == 0:
        return True, ""
    output = (result.stderr or result.stdout).strip()
    return False, output.splitlines()[-1] if output else f"code {result.returncode}"


def repair_installation(repairs: set[str]) -> tuple[bool, str]:
    setup_path = PROJECT_DIR / "setup.py"
    spec = importlib.util.spec_from_file_location("spotify_auto_setup", setup_path)
    if spec is None or spec.loader is None:
        return False, f"installateur introuvable : {setup_path}"
    installer = importlib.util.module_from_spec(spec)

    try:
        spec.loader.exec_module(installer)
        if os.name == "nt":
            python = installer.VENV_DIR / "Scripts" / "python.exe"
            if "venv" in repairs:
                installer.venv.EnvBuilder(with_pip=True).create(installer.VENV_DIR)
            if "python" in repairs or "venv" in repairs:
                installer.install_dependencies(python)
            if "shortcuts" in repairs:
                pythonw = installer.VENV_DIR / "Scripts" / "pythonw.exe"
                if not pythonw.is_file():
                    pythonw = python
                installer.create_windows_shortcut(
                    installer.DESKTOP_DIR / installer.SHORTCUT_NAME,
                    pythonw,
                )
                installer.create_windows_shortcut(
                    installer.PROGRAMS_DIR / installer.SHORTCUT_NAME,
                    pythonw,
                )
        else:
            if "system" in repairs:
                manager = installer.distro_manager()
                installer.install_packages(manager, installer.system_packages(manager))
            python = installer.VENV_DIR / "bin" / "python"
            if "venv" in repairs:
                installer.venv.EnvBuilder(
                    system_site_packages=True,
                    with_pip=True,
                    symlinks=True,
                ).create(installer.VENV_DIR)
            if "python" in repairs or "venv" in repairs:
                subprocess.run(
                    [
                        str(python),
                        "-m",
                        "pip",
                        "install",
                        "-r",
                        str(PROJECT_DIR / "requirements-linux.txt"),
                    ],
                    check=True,
                )
            if "shortcuts" in repairs:
                installer.create_command(python)
                installer.create_linux_shortcut(
                    installer.COMMAND_FILE,
                    python,
                    configure_autostart=False,
                )
    except (
        ImportError,
        OSError,
        RuntimeError,
        SyntaxError,
        subprocess.SubprocessError,
    ) as exc:
        return False, str(exc)
    return True, "réparations appliquées"


def debug_installation(auto_fix: bool = True) -> int:
    failures = 0
    warnings = 0
    repair_needs = set()
    expected_python = (
        PROJECT_DIR / ".venv" / "Scripts" / "python.exe"
        if os.name == "nt"
        else PROJECT_DIR / ".venv" / "bin" / "python"
    )
    in_project_venv = Path(sys.prefix).resolve() == (
        PROJECT_DIR / ".venv"
    ).resolve()

    if expected_python.is_file() and not in_project_venv:
        print("Diagnostic relancé avec l'interpréteur du projet.")
        try:
            result = subprocess.run(
                [str(expected_python), str(PROJECT_DIR / "cli.py"), "debug"],
                cwd=PROJECT_DIR,
                check=False,
            )
        except OSError as exc:
            append_error("Impossible de relancer le diagnostic", exc)
            print(f"[ERREUR] Impossible de relancer le diagnostic : {exc}")
            return 1
        return result.returncode

    def report(
        label: str,
        ok: bool,
        detail: str = "",
        warning: bool = False,
        repair: str | None = None,
    ):
        nonlocal failures, warnings
        if ok:
            status = "OK"
        elif warning:
            status = "AVERTISSEMENT"
            warnings += 1
        else:
            status = "ERREUR"
            failures += 1
            if repair:
                repair_needs.add(repair)
        if status != "OK":
            append_error(
                f"[{status}] {label}" + (f" — {detail}" if detail else "")
            )
        print(f"[{status}] {label}" + (f" — {detail}" if detail else ""))

    print("=== Diagnostic local de spotify_auto ===")
    report("Système", True, platform.system())
    report(
        "Version Python",
        sys.version_info >= (3, 10),
        f"{platform.python_version()} — {sys.executable}",
    )
    report(
        "Interpréteur actif",
        in_project_venv,
        "environnement virtuel du projet" if in_project_venv else "hors du .venv",
        warning=not in_project_venv,
    )

    report(
        "Interpréteur de l'environnement virtuel",
        expected_python.is_file(),
        str(expected_python),
        repair="venv",
    )

    required_files = (
        APP_SCRIPT,
        PROJECT_DIR / "gui.py",
        PROJECT_DIR / "cli.py",
        PROJECT_DIR / "error_log.py",
        PROJECT_DIR / "Spotify_icon-icons.com_66783.png",
    )
    for path in required_files:
        report("Fichier du projet", path.is_file(), str(path))

    dependencies = (
        ("psutil", "psutil"),
        ("filelock", "filelock"),
        ("pystray", "pystray"),
        ("Pillow", "PIL"),
        ("customtkinter", "customtkinter"),
    )
    reinstall_command = "py -3 setup.py" if os.name == "nt" else "python3 setup.py"
    for label, module in dependencies:
        available = module_available(module)
        detail = "" if available else f"absente ; réinstallez avec « {reinstall_command} »"
        report(
            f"Dépendance Python {label}",
            available,
            detail,
            repair="python",
        )
    tkinter_available = module_available("tkinter")
    tkinter_detail = ""
    if not tkinter_available:
        tkinter_detail = (
            "à installer avec le gestionnaire système"
            if os.name != "nt"
            else "modifier l'installation Python pour inclure Tcl/Tk"
        )
    report(
        "Tkinter",
        tkinter_available,
        tkinter_detail,
        repair="system" if os.name != "nt" else None,
    )

    if os.name == "nt":
        for module in (
            "winrt.windows.foundation",
            "winrt.windows.foundation.collections",
            "winrt.windows.media.control",
        ):
            report(
                f"Dépendance Windows {module}",
                module_available(module),
                repair="python",
            )

        appdata = Path(
            os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming"))
        ).expanduser()
        userprofile = Path(
            os.environ.get("USERPROFILE", str(Path.home()))
        ).expanduser()
        shortcuts = (
            ("Raccourci du menu Démarrer", appdata / "Microsoft/Windows/Start Menu/Programs/spotify auto - by ARLU.lnk", False),
            ("Raccourci du Bureau", userprofile / "Desktop/spotify auto - by ARLU.lnk", False),
            ("Démarrage automatique", appdata / "Microsoft/Windows/Start Menu/Programs/Startup/spotify auto - by ARLU.lnk", True),
        )
        for label, path, optional in shortcuts:
            report(
                label,
                path.is_file(),
                str(path),
                warning=optional,
                repair="shortcuts",
            )
    else:
        report(
            "playerctl",
            shutil.which("playerctl") is not None,
            repair="system",
        )
        gtk_code = (
            'import gi; gi.require_version("Gtk", "3.0"); '
            'from gi.repository import Gtk; '
            'gi.require_version("AyatanaAppIndicator3", "0.1"); '
            'from gi.repository import AyatanaAppIndicator3'
        )
        gtk_ok, gtk_detail = check_python_import(gtk_code)
        report("GTK 3 et Ayatana AppIndicator", gtk_ok, gtk_detail, repair="system")

        data_home = Path(
            os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
        ).expanduser()
        config_home = Path(
            os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
        ).expanduser()
        desktop_file = data_home / "applications/spotify-auto.desktop"
        autostart_file = config_home / "autostart/spotify-auto.desktop"
        report(
            "Entrée du lanceur",
            desktop_file.is_file(),
            str(desktop_file),
            repair="shortcuts",
        )
        command_file = Path.home() / ".local/bin/spotify_auto"
        report(
            "Commande spotify_auto",
            command_file.is_file(),
            str(command_file),
            repair="shortcuts",
        )
        report("Démarrage automatique", autostart_file.is_file(), str(autostart_file), warning=True)
        validator = shutil.which("desktop-file-validate")
        if desktop_file.is_file() and validator:
            try:
                result = subprocess.run(
                    [validator, str(desktop_file)],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                detail = result.stderr.strip() or result.stdout.strip()
                report(
                    "Validité de l'entrée du lanceur",
                    result.returncode == 0,
                    detail,
                    repair="shortcuts",
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                report(
                    "Validation de l'entrée du lanceur",
                    False,
                    str(exc),
                    repair="shortcuts",
                )
        elif desktop_file.is_file():
            report(
                "Validation de l'entrée du lanceur",
                False,
                "desktop-file-validate n'est pas installé",
                warning=True,
            )

    settings_path = config_file()
    if settings_path.is_file():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            if not isinstance(settings, dict):
                raise ValueError("le contenu JSON doit être un objet")
            invalid = []
            for key, value in settings.items():
                if key in DEFAULTS:
                    try:
                        coerce_value(key, value)
                    except (TypeError, ValueError):
                        invalid.append(key)
            detail = str(settings_path)
            if invalid:
                detail += "; paramètres invalides : " + ", ".join(invalid)
            report("Fichier de configuration", not invalid, detail)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            report("Fichier de configuration", False, f"{settings_path} — {exc}")
    else:
        report("Fichier de configuration", False, f"pas encore créé : {settings_path}", warning=True)

    log_path = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AutoSpotify/auto_spotify.log"
        if os.name == "nt"
        else Path.home() / ".local/share/auto-spotify/auto_spotify.log"
    )
    report("Journal d'activité", log_path.is_file(), str(log_path), warning=True)

    if module_available("filelock"):
        try:
            pid = current_running_pid()
            report(
                "État du compagnon",
                True,
                f"actif (PID {pid})" if pid else "arrêté",
            )
        except (ImportError, OSError, subprocess.SubprocessError) as exc:
            report("État du compagnon", False, str(exc), warning=True)
    else:
        report(
            "État du compagnon",
            False,
            "non vérifiable car filelock est absent",
            warning=True,
        )

    if auto_fix and repair_needs:
        print("\nTentative de réparation automatique : " + ", ".join(sorted(repair_needs)))
        repaired, detail = repair_installation(repair_needs)
        if not repaired:
            failures += 1
            append_error(f"[ERREUR] Réparation automatique échouée — {detail}")
            print(f"[ERREUR] Réparation automatique échouée — {detail}")
        else:
            print("[OK] " + detail)
            if in_project_venv:
                return debug_installation(auto_fix=False)
            if expected_python.is_file():
                try:
                    result = subprocess.run(
                        [str(expected_python), str(PROJECT_DIR / "cli.py"), "debug"],
                        cwd=PROJECT_DIR,
                        check=False,
                    )
                except OSError as exc:
                    append_error("Vérification après réparation impossible", exc)
                    print(f"[ERREUR] Vérification après réparation impossible : {exc}")
                    return 1
                return result.returncode

    print()
    if failures:
        print(f"Diagnostic terminé : {failures} erreur(s), {warnings} avertissement(s).")
        return 1
    print(f"Diagnostic terminé : aucune erreur, {warnings} avertissement(s).")
    return 0


def config_menu() -> int:
    keys = list(DEFAULTS)
    try:
        while True:
            config = load_config()
            print("\nConfiguration spotify_auto")
            print("=" * 28)
            for index, key in enumerate(keys, 1):
                print(f"  {index}. {DESCRIPTIONS[key]} : {config[key]}  [{key}]")
            print("  R. Réinitialiser tous les paramètres")
            print("  0. Quitter")

            choice = input("\nVotre choix : ").strip().lower()
            if choice in ("0", "q", "quitter"):
                return 0
            if choice == "r":
                confirmation = input("Réinitialiser tous les paramètres ? [o/N] ").strip().lower()
                if confirmation == "o":
                    save_config(dict(DEFAULTS))
                    print("Tous les paramètres ont été réinitialisés.")
                continue
            if not choice.isdigit() or not 1 <= int(choice) <= len(keys):
                print("Choix invalide.")
                continue

            key = keys[int(choice) - 1]
            config = load_config()
            value = input(f"{DESCRIPTIONS[key]} [{config[key]}] : ").strip()
            if not value:
                continue
            try:
                converted = coerce_value(key, value)
            except ValueError as exc:
                print(f"Erreur : {exc}")
                continue
            config[key] = converted
            save_config(config)
            print(f"{key} = {converted}")
    except (KeyboardInterrupt, EOFError):
        print("\nMenu fermé.")
        return 0


def main():
    parser = argparse.ArgumentParser(
        description="Contrôle spotify_auto."
    )

    parser.add_argument(
        "action",
        nargs="?",
        choices=("start", "stop", "status", "config", "update", "debug"),
        default="start"
    )
    parser.add_argument("config_key", nargs="?")
    parser.add_argument("config_value", nargs="?")
    parser.add_argument("--set", nargs=2, metavar=("KEY", "VALUE"))
    parser.add_argument("--reset", nargs="?", const="*", metavar="KEY")
    parser.add_argument("--check", action="store_true", help="Vérifier les mises à jour sans les installer")

    args = parser.parse_args()
    action = args.action

    if action == "debug":
        return debug_installation()

    if action == "update":
        if args.check:
            available, message = check_available()
            print(message)
            return 0 if available or message in ("Le code est à jour.",) else 1
        updated, message = update_now()
        print(message)
        status, _ = update_status()
        return 0 if updated or status == "à jour" else 1

    if action == "start":
        updated, message = auto_update()
        if updated:
            print(message)
        elif "désactivée" not in message and "à jour" not in message:
            print(message)

    if action == "config":
        if args.reset:
            config = load_config()
            keys = list(DEFAULTS) if args.reset == "*" else [args.reset]
            for key in keys:
                if key not in DEFAULTS:
                    parser.error(f"Paramètre inconnu : {key}")
                config[key] = DEFAULTS[key]
            save_config(config)
            print("Configuration réinitialisée." if args.reset == "*" else f"{args.reset} réinitialisé.")
            return 0

        set_pair = args.set
        key = set_pair[0] if set_pair else args.config_key
        value = set_pair[1] if set_pair else args.config_value
        if key is not None:
            if key not in DEFAULTS:
                parser.error(f"Paramètre inconnu : {key}")
            if value is None:
                value = input(f"{DESCRIPTIONS[key]} [{load_config()[key]}] : ").strip()
                if not value:
                    return 0
            try:
                converted = coerce_value(key, value)
            except ValueError as exc:
                parser.error(str(exc))
            config = load_config()
            config[key] = converted
            save_config(config)
            print(f"{key} = {converted}")
            return 0

        return config_menu()

    pid = current_running_pid()

    # STATUS
    if action == "status":
        print(
            f"spotify_auto actif (PID {pid})"
            if pid else
            "spotify_auto arrêté"
        )
        return 0

    # STOP
    if action == "stop":
        if not pid:
            print("spotify_auto est déjà arrêté.")
            return 0

        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            os.kill(pid, signal.SIGTERM)

        for _ in range(50):
            if current_running_pid() != pid:
                print("spotify_auto arrêté.")
                return 0

            time.sleep(0.1)

        print(
            "Arrêt demandé ; le processus se termine encore.",
            file=sys.stderr
        )
        return 1

    # START
    if pid:
        print(f"spotify_auto est déjà actif (PID {pid}).")
        return 0

    if not PYTHON.is_file():
        parser.error(f"Interpréteur Python introuvable : {PYTHON}")

    if not APP_SCRIPT.is_file():
        parser.error(f"Fichier introuvable : {APP_SCRIPT}")

    creation_flags = (
        subprocess.CREATE_NO_WINDOW
        if os.name == "nt" else 0
    )

    environment = os.environ.copy()
    if updated:
        environment["SPOTIFY_AUTO_UPDATE_RESTART"] = "1"

    subprocess.Popen(
        [str(PYTHON), str(APP_SCRIPT)],
        cwd=PROJECT_DIR,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        creationflags=creation_flags,
        env=environment,
    )

    print("Démarrage de spotify_auto demandé.")
    return 0



#!/usr/bin/env python3
"""Menu interactif de gestion des processus Spotify et Spotify Auto."""

import os
from pathlib import Path
import subprocess
import sys
import time

try:
    import psutil
except ImportError:
    print("Dépendance manquante : installez psutil avec 'python -m pip install psutil'.")
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent
APP = ROOT / "spotify_auto.pyw"
IS_WINDOWS = os.name == "nt"


def python_executable() -> Path:
    candidates = ([ROOT / ".venv" / "Scripts" / "pythonw.exe", ROOT / ".venv" / "Scripts" / "python.exe"]
                  if IS_WINDOWS else [ROOT / ".venv" / "bin" / "python"])
    return next((p for p in candidates if p.is_file()), Path(sys.executable))


def instances() -> tuple[list[psutil.Process], list[psutil.Process]]:
    spotify, auto = [], []
    for proc in psutil.process_iter(["pid", "name", "cmdline", "memory_info"]):
        try:
            name = (proc.info["name"] or "").lower()
            args = [str(x) for x in (proc.info["cmdline"] or [])]
            # Ne jamais confondre les scripts de gestion avec le compagnon lui-même.
            if any(Path(arg).name.lower() == "spotify_auto.pyw" for arg in args):
                auto.append(proc)
            elif name in {"spotify", "spotify.exe"} or (name.startswith("spotify") and name.endswith(".exe")):
                spotify.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return sorted(spotify, key=lambda p: p.pid), sorted(auto, key=lambda p: p.pid)


def display() -> tuple[list[psutil.Process], list[psutil.Process]]:
    spotify, auto = instances()
    print("\n" + "═" * 64)
    print("  SPOTIFY AUTO  /  GESTION DES INSTANCES")
    print("═" * 64)
    for label, group in (("Spotify", spotify), ("Spotify Auto", auto)):
        print(f"\n  {label} : {len(group)} instance(s)")
        if not group:
            print("    Aucune instance détectée")
        for i, proc in enumerate(group, 1):
            try:
                mem = proc.memory_info().rss / 1024**2
                print(f"    [{i}] PID {proc.pid:<8} RAM {mem:>7.1f} Mo  {proc.name()}")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                print(f"    [{i}] PID {proc.pid} (inaccessible)")
    print("\n  1  Actualiser                 2  Démarrer Spotify Auto")
    print("  3  Arrêter Spotify Auto      4  Redémarrer Spotify Auto")
    print("  5  Fermer une instance Spotify")
    print("  6  Informations sur les processus Spotify")
    print("  0  Quitter le menu (sans arrêter Spotify Auto)")
    return spotify, auto


def stop_process(proc: psutil.Process, force: bool = False) -> bool:
    """Arrête un processus, en évitant les erreurs de réutilisation de PID."""
    pid = proc.pid
    try:
        if not proc.is_running() or proc.status() == psutil.STATUS_ZOMBIE:
            return True
        proc.terminate()
        try:
            proc.wait(timeout=3)
            print(f"  PID {pid} arrêté.")
            return True
        except psutil.TimeoutExpired:
            if not force:
                print(f"  PID {pid} ne répond pas à l'arrêt normal.")
                return False
            print(f"  PID {pid} : tentative d'arrêt forcé...")
            proc.kill()
            try:
                proc.wait(timeout=3)
                print(f"  PID {pid} arrêté de force.")
                return True
            except psutil.TimeoutExpired:
                print(f"  PID {pid} reste actif après l'arrêt forcé.")
                return False
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        return True
    except psutil.AccessDenied:
        print(f"  PID {pid} : permission refusée (vérifie l'utilisateur propriétaire).")
        return False
    except psutil.Error as exc:
        print(f"  PID {pid} : {exc}")
        return False


def start_auto() -> None:
    _, running = instances()
    if running:
        print("  Spotify Auto est déjà lancé ; aucun doublon créé.")
        return
    if not APP.is_file():
        print("  Fichier spotify_auto.pyw introuvable.")
        return
    kwargs = {"cwd": str(ROOT), "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
              "stderr": subprocess.DEVNULL}
    if IS_WINDOWS:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kwargs["start_new_session"] = True
    try:
        child = subprocess.Popen([str(python_executable()), str(APP)], **kwargs)
        time.sleep(0.7)
        if child.poll() is not None:
            print("  Le compagnon s'est arrêté au démarrage. Consultez son journal.")
        else:
            print(f"  Démarrage demandé (PID {child.pid}).")
    except OSError as exc:
        print(f"  Échec du démarrage : {exc}")


def stop_auto() -> bool:
    _, running = instances()
    if not running:
        print("  Spotify Auto est déjà arrêté.")
        return True
    print(f"  Arrêt de {len(running)} instance(s) Spotify Auto...")
    failed = []
    for proc in running:
        if not stop_process(proc):
            failed.append(proc)
    if failed:
        print("  Certains processus résistent à l'arrêt normal.")
        if input("  Forcer l'arrêt de ces processus ? [o/N] ").strip().lower() == "o":
            for proc in failed:
                stop_process(proc, force=True)
    time.sleep(0.3)
    _, remaining = instances()
    if remaining:
        print("  Instance(s) toujours détectée(s) : " + ", ".join(str(p.pid) for p in remaining))
        return False
    print("  Toutes les instances Spotify Auto sont arrêtées.")
    return True


def close_one(spotify: list[psutil.Process]) -> None:
    if not spotify:
        print("  Aucune instance Spotify.")
        return
    choice = input("  Numéro de l'instance à fermer (Entrée pour annuler) : ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(spotify):
        print("  Annulé.")
        return
    proc = spotify[int(choice) - 1]
    if input(f"  Confirmer la fermeture du PID {proc.pid} ? [o/N] ").strip().lower() == "o":
        print("  Instance fermée." if stop_process(proc) else "  Échec de la fermeture.")



def process_menu_main() -> int:
    try:
        while True:
            spotify, auto = display()
            choice = input("\n  Choix > ").strip()
            if choice == "0":
                return 0
            if choice == "1":
                continue
            if choice == "2":
                start_auto()
            elif choice == "3":
                stop_auto()
            elif choice == "4":
                if stop_auto():
                    start_auto()
            elif choice == "5":
                close_one(spotify)
            elif choice == "6":
                print("  Spotify utilise normalement plusieurs processus (audio, interface, GPU...).")
                print("  Ne ferme pas ces processus en pensant supprimer des instances en double.")
            else:
                print("  Choix inconnu.")
    except (KeyboardInterrupt, EOFError):
        print("\n  Menu fermé.")
        return 0




if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "process-menu":
        raise SystemExit(process_menu_main())
    raise SystemExit(main())

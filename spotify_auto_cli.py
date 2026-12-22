
#!/usr/bin/env python3
"""Cross-platform start and stop controller for spotify_auto."""

import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from instance_control import APP_SCRIPT, running_pid
from spotify_auto_config import DEFAULTS, DESCRIPTIONS, coerce_value, load_config, save_config
from spotify_updater import auto_update, check_available, update_now, update_status


PROJECT_DIR = Path(__file__).resolve().parent

# Use the current Python interpreter on Windows.
# Use the project virtual environment on Linux.
if os.name == "nt":
    PYTHON = Path(sys.executable)
else:
    PYTHON = PROJECT_DIR / ".venv/bin/python"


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
        choices=("start", "stop", "status", "config", "update"),
        default="start"
    )
    parser.add_argument("config_key", nargs="?")
    parser.add_argument("config_value", nargs="?")
    parser.add_argument("--set", nargs=2, metavar=("KEY", "VALUE"))
    parser.add_argument("--reset", nargs="?", const="*", metavar="KEY")
    parser.add_argument("--check", action="store_true", help="Vérifier les mises à jour sans les installer")

    args = parser.parse_args()
    action = args.action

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

    pid = running_pid()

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
                check=False
            )
        else:
            os.kill(pid, signal.SIGTERM)

        for _ in range(50):
            if running_pid() != pid:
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


if __name__ == "__main__":
    sys.exit(main())
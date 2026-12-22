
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


PROJECT_DIR = Path(__file__).resolve().parent

# Use the current Python interpreter on Windows.
# Use the project virtual environment on Linux.
if os.name == "nt":
    PYTHON = Path(sys.executable)
else:
    PYTHON = PROJECT_DIR / ".venv/bin/python"


def main():
    parser = argparse.ArgumentParser(
        description="Contrôle spotify_auto."
    )

    parser.add_argument(
        "action",
        nargs="?",
        choices=("start", "stop", "status"),
        default="start"
    )

    action = parser.parse_args().action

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

    subprocess.Popen(
        [str(PYTHON), str(APP_SCRIPT)],
        cwd=PROJECT_DIR,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        creationflags=creation_flags
    )

    print("Démarrage de spotify_auto demandé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
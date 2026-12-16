#!/usr/bin/env python3
"""Start and stop the installed Linux companion."""

import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from instance_control import APP_SCRIPT, running_pid


PYTHON = Path(__file__).resolve().parent / ".venv/bin/python"


def main():
    parser = argparse.ArgumentParser(description="Contrôle spotify_auto sous Linux.")
    parser.add_argument("action", nargs="?", choices=("start", "stop", "status"), default="start")
    action = parser.parse_args().action
    pid = running_pid()
    if action == "status":
        print(f"spotify_auto actif (PID {pid})" if pid else "spotify_auto arrêté")
        return 0
    if action == "stop":
        if not pid:
            print("spotify_auto est déjà arrêté.")
            return 0
        os.kill(pid, signal.SIGTERM)
        for _ in range(50):
            if running_pid() != pid:
                print("spotify_auto arrêté.")
                return 0
            time.sleep(0.1)
        print("Arrêt demandé ; le processus se termine encore.", file=sys.stderr)
        return 1
    if pid:
        print(f"spotify_auto est déjà actif (PID {pid}).")
        return 0
    if not PYTHON.is_file():
        parser.error("environnement Python absent ; relancez linux_setup.py")
    subprocess.Popen(
        [str(PYTHON), str(APP_SCRIPT)],
        cwd=APP_SCRIPT.parent,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    print("Démarrage de spotify_auto demandé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

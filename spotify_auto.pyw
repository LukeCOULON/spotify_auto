#!/usr/bin/env python3
"""Point d'entrée principal de spotify_auto."""

import os
import subprocess
import sys
from pathlib import Path

from core import acquire_instance, auto_update, log, main


if __name__ == "__main__":
    instance_lock = acquire_instance()
    if instance_lock is None:
        sys.exit(0)
    try:
        if not os.environ.get("SPOTIFY_AUTO_UPDATE_RESTART"):
            updated, update_message = auto_update()
            if updated:
                log(update_message)
                environment = os.environ.copy()
                environment["SPOTIFY_AUTO_UPDATE_RESTART"] = "1"
                subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve())],
                    cwd=str(Path(__file__).resolve().parent),
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                sys.exit(0)
        sys.exit(main())
    finally:
        instance_lock.release()

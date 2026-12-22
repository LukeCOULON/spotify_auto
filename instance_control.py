
"""Cross-platform process lock and safe lookup for spotify_auto."""

import os
import subprocess
from pathlib import Path
from filelock import FileLock, Timeout


APP_SCRIPT = Path(__file__).resolve().with_name("spotify_auto.pyw")

if os.name == "nt":
    PID_FILE = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        / "auto-spotify"
        / "spotify_auto.pid"
    )
else:
    PID_FILE = Path.home() / ".local/share/auto-spotify/spotify_auto.pid"

LOCK_FILE = PID_FILE.with_suffix(".lock")


def acquire_instance():
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)

    lock = FileLock(str(LOCK_FILE), timeout=0)

    try:
        lock.acquire()
    except Timeout:
        return None

    PID_FILE.write_text(str(os.getpid()))
    return lock


def running_pid():
    try:
        pid = int(PID_FILE.read_text().strip())

        if pid <= 0:
            return None

        if os.name == "nt":
            result = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"(Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}').CommandLine"
                ],
                capture_output=True,
                text=True,
                timeout=5
            )

            if str(APP_SCRIPT).lower() in result.stdout.lower():
                return pid

        else:
            args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")

            if str(APP_SCRIPT).encode() in args:
                return pid

    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass

    return None
"""Linux process lock and safe lookup for spotify_auto."""

import fcntl
import os
from pathlib import Path


APP_SCRIPT = Path(__file__).resolve().with_name("spotify_auto.pyw")
PID_FILE = Path.home() / ".local/share/auto-spotify/spotify_auto.pid"


def acquire_instance():
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    handle = PID_FILE.open("a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    handle.seek(0)
    handle.truncate()
    handle.write(str(os.getpid()))
    handle.flush()
    return handle


def running_pid():
    try:
        pid = int(PID_FILE.read_text().strip())
        if pid <= 0:
            return None
        args = (Path(f"/proc/{pid}/cmdline").read_bytes()).split(b"\0")
        if str(APP_SCRIPT).encode() in args:
            return pid
    except (OSError, ValueError):
        pass
    return None

"""Append application errors to the user's plain-text error log."""

from datetime import datetime
import os
from pathlib import Path
import sys
import traceback


def error_log_path() -> Path:
    if os.name == "nt":
        data_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AutoSpotify"
    else:
        data_dir = Path.home() / ".local" / "share" / "auto-spotify"
    return data_dir / "auto_spotify_errors.txt"


def append_error(message, exception=None, traceback_object=None):
    path = error_log_path()
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    entry = f"[{timestamp}] {message}"
    if exception is not None:
        traceback_object = traceback_object or exception.__traceback__
        entry += "\n" + "".join(
            traceback.format_exception(
                type(exception),
                exception,
                traceback_object,
            )
        ).rstrip()

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log_file:
            log_file.write(entry + "\n\n")
    except OSError as error:
        print(f"Impossible d'écrire le journal d'erreurs {path} : {error}", file=sys.stderr)

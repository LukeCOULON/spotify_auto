"""Pure helpers for Spotify process and advertisement detection."""

import ntpath
import os
import shlex


def is_real_spotify_process(command, executable=None, windows=None):
    """Return whether argv/executable describe a Spotify main process.

    Keep executable paths separate from argv parsing so Windows paths containing
    spaces remain intact. Child Chromium processes are filtered by their args.
    """
    if windows is None:
        windows = os.name == "nt"
    if isinstance(command, (list, tuple)):
        argv = [str(part) for part in command]
    elif command:
        try:
            argv = shlex.split(str(command), posix=not windows)
        except ValueError:
            argv = [str(command)]
    else:
        argv = []
    executable = str(executable or (argv[0] if argv else "")).strip('"')
    basename = (ntpath.basename(executable) if windows else os.path.basename(executable)).lower()
    if basename not in ({"spotify.exe"} if windows else {"spotify"}):
        return False
    child_markers = (
        "--type=", "--utility-sub-type=", "--renderer-client-id=",
        "--gpu-preferences=", "--shared-files",
    )
    return not any(marker in " ".join(argv[1:]).lower() for marker in child_markers)


def is_possible_ad(status, title, artist, album, track_uri=""):
    """Conservative ad hint: incomplete metadata alone never means an ad."""
    if status != "playing":
        return False
    metadata = f"{title or ''} {track_uri or ''}".casefold()
    explicit_markers = ("spotify:ad:", "spotify:ad/", "advertisement", "publicité", "publicite")
    return any(marker in metadata for marker in explicit_markers)

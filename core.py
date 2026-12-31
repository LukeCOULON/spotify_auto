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


#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
===========================================================
                    AUTO SPOTIFY v3
                 CachyOS / Arch Linux / Windows
===========================================================

Fonctions :
- Installation Linux via setup_linux.py
- Détection et journalisation des erreurs
- Détection du vrai processus principal Spotify
- Fermeture des instances Spotify supplémentaires
- Contrôle média MPRIS (Linux) / Windows Media (Windows)
- Détection des publicités via métadonnées
- Passage au morceau suivant sur marqueur de publicité explicite
- Redémarrage manuel de Spotify
- Icône tray
===========================================================
"""

import os
import sys
import time
import signal
import subprocess
import shutil
import importlib.util
import logging
import threading
import re
from pathlib import Path

detect_possible_ad = is_possible_ad

from config import load_config
from error_log import append_error
from updater import auto_update


# =========================================================
# CONFIGURATION
# =========================================================

APP_NAME = "Auto Spotify"
BRAND = "spotify_auto — by ARLU"
PROJECT_DIR = Path(__file__).resolve().parent
TRAY_ICON_FILE = PROJECT_DIR / "Spotify_icon-icons.com_66783.png"

CHECK_INTERVAL = 0.5
AD_CONFIRMATION_TIME = 4.0

PLAYER_TIMEOUT = 30.0
LAUNCH_RETRIES = 3
LAUNCH_WAIT = 2.0

# Répertoire utilisé pour l'environnement Python
if os.name == "nt":
    APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AutoSpotify"
else:
    APP_DIR = Path.home() / ".local" / "share" / "auto-spotify"

runtime_config = load_config()
CHECK_INTERVAL = float(runtime_config["check_interval"])
AD_CONFIRMATION_TIME = float(runtime_config["ad_confirmation_time"])
PLAYER_TIMEOUT = float(runtime_config["player_timeout"])
LAUNCH_RETRIES = int(runtime_config["launch_retries"])
LAUNCH_WAIT = float(runtime_config["launch_wait"])
METADATA_RESTART_COOLDOWN = float(runtime_config["metadata_restart_cooldown"])

# =========================================================
# ÉTAT GLOBAL
# =========================================================

running = True

spotify_pid = None
spotify_player = None

ad_since = None
last_ad_action = 0
missing_metadata_since = None
last_metadata_restart = 0.0

tray_icon = None
monitor_thread = None
tray_thread = None
action_lock = threading.RLock()
stop_event = threading.Event()
hud_last_frame = None
# Keep WinRT session objects within their calling thread and one poll interval.
WINDOWS_SESSION_CACHE_TTL = 0.5
windows_session_cache = threading.local()


# =========================================================
# UTILITAIRES
# =========================================================

def log(message, level=logging.INFO):
    logging.log(level, message)
    if level >= logging.WARNING:
        append_error(f"{logging.getLevelName(level)}: {message}")


def terminal_hud():
    """Show a compact live dashboard when launched in an interactive terminal."""
    global hud_last_frame
    if not sys.stdout.isatty():
        return
    status = get_status()
    title, artist, _ = get_metadata()
    clean = lambda value: re.sub(r"[\x00-\x1f\x7f-\x9f]", "", str(value or ""))[:45]
    state = {"playing": "EN LECTURE", "paused": "EN PAUSE"}.get(status, "EN ATTENTE")
    track = clean(title) or "Aucun titre disponible"
    artist = clean(artist) or "Artiste inconnu"
    frame = (state, track, artist, spotify_pid, bool(spotify_player))
    if frame == hud_last_frame:
        return
    hud_last_frame = frame
    if "NO_COLOR" in os.environ:
        green = blue = dim = reset = ""
    else:
        green, blue, dim, reset = "\033[38;5;48m", "\033[38;5;39m", "\033[2m", "\033[0m"
    lines = [
        f"{green}╭────────────────────────────────────────────────────────────╮{reset}",
        f"{green}│{reset}  ●  {BRAND:<55}{green}│{reset}",
        f"{green}├────────────────────────────────────────────────────────────┤{reset}",
        f"{green}│{reset}  ÉTAT       {blue}{state:<46}{reset}{green}│{reset}",
        f"{green}│{reset}  MORCEAU    {track:<46}{green}│{reset}",
        f"{green}│{reset}  ARTISTE    {artist:<46}{green}│{reset}",
        f"{green}│{reset}  SPOTIFY    {str(spotify_pid or 'non détecté'):<46}{green}│{reset}",
        f"{green}╰────────────────────────────────────────────────────────────╯{reset}",
        f"{dim}  Commandes : icône système  •  Quitter : Ctrl+C{reset}",
    ]
    print("\033[2J\033[H" + "\n".join(lines), flush=True)


def configure_logging():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    log_path = APP_DIR / "auto_spotify.log"
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )


def command_exists(command):
    return shutil.which(command) is not None


def run_command(
    command,
    capture_output=True,
    check=False,
    timeout=None,
):
    try:
        return subprocess.run(
            command,
            text=True,
            capture_output=capture_output,
            check=check,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as exc:
        log(f"Échec de la commande {command!r}: {exc}", logging.WARNING)
        return None


def command_output(command, timeout=5):
    result = run_command(
        command,
        capture_output=True,
        check=False,
        timeout=timeout,
    )

    if result is None or result.returncode != 0:
        return ""

    return result.stdout.strip()


# =========================================================
# DÉTECTION DISTRIBUTION
# =========================================================

def detect_distribution():
    if Path("/etc/arch-release").exists():
        return "arch"

    os_release = Path("/etc/os-release")

    if os_release.exists():
        try:
            data = os_release.read_text(
                encoding="utf-8",
                errors="ignore",
            ).lower()

            if (
                "id=cachyos" in data
                or "id=arch" in data
                or "id_like=arch" in data
            ):
                return "arch"

            if (
                "id=ubuntu" in data
                or "id=debian" in data
                or "id_like=debian" in data
            ):
                return "debian"

        except Exception:
            pass

    if command_exists("pacman"):
        return "arch"

    if command_exists("apt-get"):
        return "debian"

    return "unknown"


# =========================================================
# VÉRIFICATION D'UNE COMMANDE
# =========================================================

def ensure_system_dependencies():
    if os.name == "nt":
        return True
    distro = detect_distribution()
    if distro == "unknown":
        log("Distribution Linux non reconnue; vérifiez les dépendances manuellement.", logging.ERROR)
        return False
    if not command_exists("playerctl"):
        log("playerctl manque. Installez-le avec le gestionnaire de paquets de votre système.", logging.ERROR)
        return False
    return True


# =========================================================
# PYTHON / VENV
# =========================================================

def python_module_available(module_name):
    try:
        return importlib.util.find_spec(module_name) is not None
    except Exception:
        return False


def python_dependencies_missing():
    missing = []

    if not python_module_available("pystray"):
        missing.append("pystray")

    if not python_module_available("PIL"):
        missing.append("Pillow")

    if not python_module_available("psutil"):
        missing.append("psutil")

    if os.name == "nt":
        if not python_module_available("winrt.windows.foundation"):
            missing.append("winrt-Windows.Foundation")
        if not python_module_available("winrt.windows.foundation.collections"):
            missing.append("winrt-Windows.Foundation.Collections")
        if not python_module_available("winrt.windows.media.control"):
            missing.append("winrt-Windows.Media.Control")

    return missing


def ensure_python_dependencies():
    missing = python_dependencies_missing()
    if not missing:
        return True
    log(
        "Dépendances Python manquantes: " + ", ".join(missing)
        + ". Consultez README.md pour les installer dans un environnement virtuel.",
        logging.ERROR,
    )
    return False


# =========================================================
# IMPORTS OPTIONNELS APRÈS INSTALLATION
# =========================================================

def load_tray_modules():
    try:
        import pystray
        from PIL import Image, ImageDraw

        return pystray, Image, ImageDraw

    except Exception as exc:
        log(f"Icône système indisponible: {exc}", logging.WARNING)
        return None, None, None




# =========================================================
# PROCESSUS
# =========================================================

def get_process_list():
    try:
        import psutil
    except ImportError:
        return []

    processes = []

    for proc in psutil.process_iter(["pid", "ppid", "name", "exe", "cmdline"]):
        try:
            info = proc.info
            pid = int(info["pid"])
            ppid = int(info.get("ppid") or 0)

            if os.name == "nt":
                pgid = 0
            else:
                try:
                    pgid = os.getpgid(pid)
                except Exception:
                    pgid = 0

            cmdline = info.get("cmdline") or []
            executable = info.get("exe") or info.get("name") or ""
            if not cmdline:
                cmdline = [executable] if executable else []
            command = cmdline if isinstance(cmdline, list) else [str(cmdline)]

            processes.append({
                "pid": pid,
                "ppid": ppid,
                "pgid": pgid,
                "command": command,
                "executable": executable,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        except Exception:
            continue

    return processes




def get_spotify_main_processes():
    processes = get_process_list()
    result = [p for p in processes if is_real_spotify_process(p["command"], p.get("executable"), os.name == "nt") ]
    return sorted(result, key=lambda item: item["pid"])


def get_process_tree(root_pid):
    processes = get_process_list()
    children = {}

    for process in processes:
        children.setdefault(process["ppid"], []).append(process)

    result = []
    queue = [root_pid]
    visited = set()

    while queue:
        pid = queue.pop(0)
        if pid in visited:
            continue

        visited.add(pid)

        for child in children.get(pid, []):
            result.append(child)
            queue.append(child["pid"])

    return result


def process_exists(pid):
    try:
        import psutil
        return psutil.pid_exists(int(pid))
    except Exception:
        try:
            os.kill(pid, 0)
            return True
        except Exception:
            return False


def terminate_pid(pid, name="processus"):
    if not process_exists(pid):
        return

    try:
        if os.name == "nt":
            run_command(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                check=False,
                timeout=10,
            )
        else:
            os.kill(pid, signal.SIGTERM)
    except Exception:
        pass


def kill_pid(pid):
    if not process_exists(pid):
        return

    try:
        if os.name == "nt":
            run_command(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                check=False,
                timeout=10,
            )
        else:
            os.kill(pid, signal.SIGKILL)
    except Exception:
        pass


def terminate_process_tree(root_pid):
    if os.name == "nt":
        terminate_pid(root_pid, "instance Spotify")
        deadline = time.time() + 3.0
        while time.time() < deadline:
            if not process_exists(root_pid):
                return
            time.sleep(0.1)
        kill_pid(root_pid)
        return

    descendants = get_process_tree(root_pid)

    for process in reversed(descendants):
        terminate_pid(process["pid"], "processus Spotify enfant")

    terminate_pid(root_pid, "instance Spotify")

    deadline = time.time() + 3.0
    while time.time() < deadline:
        if not process_exists(root_pid):
            return
        time.sleep(0.1)

    if process_exists(root_pid):
        descendants = get_process_tree(root_pid)
        for process in descendants:
            kill_pid(process["pid"])
        kill_pid(root_pid)


# =========================================================
# GESTION DES INSTANCES
# =========================================================

def choose_instance_to_keep(instances):
    if not instances:
        return None

    if spotify_pid:
        for process in instances:
            if process["pid"] == spotify_pid:
                return process

    return instances[0]


def close_extra_spotify_instances():
    global spotify_pid

    instances = get_spotify_main_processes()

    if not instances:
        spotify_pid = None
        return None

    keep = choose_instance_to_keep(instances)

    if keep is None:
        return None

    spotify_pid = keep["pid"]

    for process in instances:
        if process["pid"] == keep["pid"]:
            continue
        terminate_process_tree(process["pid"])

    return spotify_pid


def kill_all_spotify_instances():
    global spotify_pid

    instances = get_spotify_main_processes()

    if not instances:
        spotify_pid = None
        return

    for process in instances:
        terminate_process_tree(process["pid"])

    spotify_pid = None


# =========================================================
# RECHERCHE DE SPOTIFY
# =========================================================

def find_spotify_binary():
    candidates = []

    spotify_path = shutil.which("spotify")
    if spotify_path:
        candidates.append(Path(spotify_path))

    if os.name == "nt":
        appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        localappdata = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        program_files = Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
        program_files_x86 = Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)"))

        candidates.extend([
            appdata / "Spotify" / "Spotify.exe",
            localappdata / "Spotify" / "Spotify.exe",
            program_files / "Spotify" / "Spotify.exe",
            program_files_x86 / "Spotify" / "Spotify.exe",
            localappdata / "Microsoft/WindowsApps/Spotify.exe",
        ])
    else:
        candidates.extend([
            Path.home() / ".local/share/spotify-launcher/install/usr/share/spotify/spotify",
            Path.home() / ".local/share/spotify-launcher/install/usr/bin/spotify",
            Path.home() / ".local/bin/spotify",
            Path("/opt/spotify/spotify"),
            Path("/usr/share/spotify/spotify"),
            Path("/usr/lib/spotify/spotify"),
        ])

    for candidate in candidates:
        try:
            if candidate.is_file():
                if os.name == "nt" or os.access(candidate, os.X_OK):
                    return str(candidate)
        except Exception:
            pass

    return None


def find_spotify_launcher():
    if os.name == "nt":
        return None

    candidates = [
        shutil.which("spotify-launcher"),
        str(Path.home() / ".local/bin/spotify-launcher"),
    ]

    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if path.exists() and os.access(path, os.X_OK):
            return str(path)

    return None


def detect_spotify_installation():
    binary = find_spotify_binary()
    if binary:
        return "binary", binary

    launcher = find_spotify_launcher()
    if launcher:
        return "launcher", launcher

    if os.name != "nt" and command_exists("snap"):
        result = run_command(["snap", "list", "spotify"], capture_output=True, check=False)
        if result and result.returncode == 0:
            return "snap", "spotify"

    if os.name != "nt" and command_exists("flatpak"):
        result = run_command(["flatpak", "info", "com.spotify.Client"], capture_output=True, check=False)
        if result and result.returncode == 0:
            return "flatpak", "com.spotify.Client"

    return None, None


# =========================================================
# LANCEMENT SPOTIFY
# =========================================================

def launch_spotify():
    with action_lock:
        return _launch_spotify_locked()


def _launch_spotify_locked():
    global spotify_pid

    installation, command = detect_spotify_installation()

    if not command:
        return False

    for _ in range(LAUNCH_RETRIES):
        if stop_event.is_set() or not running:
            return False
        try:
            if installation == "flatpak":
                process = subprocess.Popen(
                    ["flatpak", "run", command],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            elif installation == "snap":
                process = subprocess.Popen(
                    ["snap", "run", "spotify"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                if os.name == "nt":
                    process = subprocess.Popen(
                        [command],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                else:
                    process = subprocess.Popen(
                        [command],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )

            if stop_event.wait(LAUNCH_WAIT):
                return False

            instances = get_spotify_main_processes()
            if instances:
                keep = choose_instance_to_keep(instances)
                if keep:
                    spotify_pid = keep["pid"]
                    close_extra_spotify_instances()
                    return True

            if process.poll() is None:
                pass

        except Exception as exc:
            log(f"Échec du lancement de Spotify: {exc}", logging.WARNING)

        if stop_event.wait(1):
            return False

    return False

# =========================================================
# REDÉMARRAGE
# =========================================================

def restart_spotify(skip_after_restart=False):
    """Redémarrage manuel ou ultime solution après échec de « Suivant »."""
    global spotify_player, ad_since
    with action_lock:
        ad_since = None
        kill_all_spotify_instances()
        spotify_player = None
        if stop_event.wait(1):
            return False
        if not _launch_spotify_locked():
            log("Impossible de relancer Spotify.", logging.ERROR)
            return False
        wait_for_mpris()
        if skip_after_restart:
            player_next()
        player_play()
        return True




# =========================================================
# CONTRÔLE MÉDIA
# =========================================================

def _windows_media_manager():
    try:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager
        )
        return GlobalSystemMediaTransportControlsSessionManager
    except ImportError:
        return None


def _invalidate_windows_session(session):
    if getattr(windows_session_cache, "session", None) is session:
        windows_session_cache.checked_at = None
        windows_session_cache.session = None


def _windows_async(operation):
    if hasattr(operation, "get"):
        return operation.get()

    import asyncio
    return asyncio.run(operation)


def windows_get_session():
    now = time.monotonic()
    checked_at = getattr(windows_session_cache, "checked_at", None)
    if checked_at is not None and now - checked_at < WINDOWS_SESSION_CACHE_TTL:
        return windows_session_cache.session

    manager_class = _windows_media_manager()
    if manager_class is None:
        windows_session_cache.checked_at = now
        windows_session_cache.session = None
        return None

    session = None
    try:
        manager = _windows_async(manager_class.request_async())
        sessions = manager.get_sessions()

        for candidate in sessions:
            try:
                source = candidate.source_app_user_model_id or ""
                if "spotify" in source.lower():
                    session = candidate
                    break
            except Exception:
                continue

        if session is None:
            current = manager.get_current_session()
        else:
            current = None
        if current:
            try:
                source = current.source_app_user_model_id or ""
                if "spotify" in source.lower():
                    session = current
            except Exception:
                pass
    except Exception:
        pass

    windows_session_cache.checked_at = now
    windows_session_cache.session = session
    return session


def get_player_list():
    if os.name == "nt":
        return ["spotify"] if windows_get_session() else []

    output = command_output(["playerctl", "-l"])
    if not output:
        return []

    return [line.strip() for line in output.splitlines() if line.strip()]


def find_mpris_spotify():
    if os.name == "nt":
        return "spotify" if windows_get_session() else None

    players = get_player_list()
    if not players:
        return None

    for player in players:
        if player.lower() == "spotify":
            return player

    for player in players:
        if "spotify" in player.lower():
            return player

    return None


def wait_for_mpris(timeout=PLAYER_TIMEOUT):
    global spotify_player

    start = time.time()

    while time.time() - start < timeout and not stop_event.is_set():
        player = find_mpris_spotify()
        if player:
            spotify_player = player
            return player
        stop_event.wait(0.5)

    return None


def playerctl_command(arguments):
    global spotify_player

    if os.name == "nt":
        session = windows_get_session()
        if session is None:
            spotify_player = None
            return None

        try:
            action = arguments[0]

            if action == "status":
                info = session.get_playback_info()
                return info.playback_status.name.lower()

            if action == "play":
                return _windows_async(session.try_play_async())

            if action == "pause":
                return _windows_async(session.try_pause_async())

            if action == "next":
                return _windows_async(session.try_skip_next_async())

            if action in ("previous", "prev"):
                return _windows_async(session.try_skip_previous_async())

            if action == "metadata":
                props = _windows_async(session.try_get_media_properties_async())
                title = getattr(props, "title", "") or ""
                artist = getattr(props, "artist", "") or ""
                album = getattr(props, "album_title", "") or ""
                return f"{title}|{artist}|{album}"
        except Exception:
            _invalidate_windows_session(session)
            return None

        return None

    player = spotify_player
    if not player:
        player = find_mpris_spotify()

    if not player:
        return None

    result = run_command(
        ["playerctl", "-p", player, *arguments],
        capture_output=True,
        check=False,
        timeout=5,
    )

    if result is None or result.returncode != 0:
        new_player = find_mpris_spotify()
        if new_player and new_player != player:
            spotify_player = new_player
            result = run_command(
                ["playerctl", "-p", new_player, *arguments],
                capture_output=True,
                check=False,
                timeout=5,
            )

    return result


def get_status():
    if os.name == "nt":
        result = playerctl_command(["status"])
        return str(result).strip().lower() if result else ""

    result = playerctl_command(["status"])

    if result is None or result.returncode != 0:
        return ""

    return result.stdout.strip().lower()


def get_metadata():
    if os.name == "nt":
        result = playerctl_command(["metadata"])
        if not result:
            return "", "", ""

        parts = str(result).split("|")
        while len(parts) < 3:
            parts.append("")

        return parts[0].strip(), parts[1].strip(), parts[2].strip()

    result = playerctl_command(
        ["metadata", "--format", "{{title}}|{{artist}}|{{album}}"]
    )

    if result is None or result.returncode != 0:
        return "", "", ""

    parts = result.stdout.strip().split("|")
    while len(parts) < 3:
        parts.append("")

    return parts[0].strip(), parts[1].strip(), parts[2].strip()


def player_play():
    playerctl_command(["play"])


def player_pause():
    playerctl_command(["pause"])


def player_next():
    return playerctl_command(["next"])


def media_action_succeeded(result):
    if result is None or result is False:
        return False
    if hasattr(result, "returncode"):
        return result.returncode == 0
    return True


def player_previous():
    playerctl_command(["previous"])


# =========================================================
# DÉTECTION DES PUBLICITÉS
# =========================================================

def get_track_uri():
    if os.name == "nt":
        session = windows_get_session()
        if session is None:
            return ""
        try:
            props = _windows_async(session.try_get_media_properties_async())
            return str(getattr(props, "track_id", "") or "")
        except Exception as exc:
            _invalidate_windows_session(session)
            log(f"Lecture de l'identifiant média Windows impossible: {exc}", logging.DEBUG)
            return ""
    result = playerctl_command(["metadata", "--format", "{{mpris:trackid}}|{{xesam:url}}"])
    if result is None or result.returncode != 0:
        return ""
    return result.stdout.strip()


def is_possible_ad(status, title, artist, album, track_uri=""):
    return detect_possible_ad(status, title, artist, album, track_uri)


def metadata_unavailable(value, kind):
    """Detect absent/unavailable metadata without confusing ordinary titles."""
    normalized = " ".join(str(value or "").casefold().split())
    return normalized in {
        "", "unknown", "unavailable", "not available", "n/a", "none",
        "indisponible", "inconnu", "inconnue",
        f"{kind} indisponible", f"{kind} inconnu", f"{kind} inconnue",
        f"unknown {('artist' if kind == 'artiste' else 'album')}",
        f"{('artist' if kind == 'artiste' else 'album')} unavailable",
    }


def check_missing_metadata(status, title, artist, album):
    """Restart only after persistent missing metadata, with a cooldown."""
    global missing_metadata_since, last_metadata_restart, last_ad_action
    now = time.monotonic()
    if status != "playing" or not str(title or "").strip():
        missing_metadata_since = None
        return False
    if not (metadata_unavailable(artist, "artiste") or metadata_unavailable(album, "album")):
        missing_metadata_since = None
        return False
    if missing_metadata_since is None:
        missing_metadata_since = now
        return False
    if now - missing_metadata_since < AD_CONFIRMATION_TIME:
        return False
    if now - last_metadata_restart < METADATA_RESTART_COOLDOWN:
        return False
    last_metadata_restart = now
    missing_metadata_since = None
    log("Artiste ou album indisponible depuis 4 s : redémarrage de Spotify.")
    restart_spotify()
    last_ad_action = time.time()
    return True


def check_for_ad():
    global ad_since, last_ad_action
    status = get_status()
    title, artist, album = get_metadata()

    if check_missing_metadata(status, title, artist, album):
        ad_since = None
        return True

    if not is_possible_ad(status, title, artist, album, get_track_uri()):
        ad_since = None
        return False

    now = time.time()
    if ad_since is None:
        ad_since = now
        return False
    if now - ad_since < AD_CONFIRMATION_TIME or now - last_ad_action < 5:
        return False

    last_ad_action = now
    if media_action_succeeded(player_next()):
        log("Publicité probable détectée; commande Suivant envoyée.")
    else:
        log("La commande Suivant a échoué; tentative de redémarrage de Spotify.", logging.WARNING)
        restart_spotify(skip_after_restart=True)
    ad_since = None
    return True


# =========================================================
# SURVEILLANCE DES INSTANCES
# =========================================================

def monitor_instances():
    with action_lock:
        instances = get_spotify_main_processes()
        _monitor_instances_locked(instances)
        return instances


def _monitor_instances_locked(instances):
    global spotify_pid

    if not instances:
        if spotify_pid is not None:
            spotify_pid = None
        return

    keep = choose_instance_to_keep(instances)

    if keep is None:
        return

    if spotify_pid != keep["pid"]:
        spotify_pid = keep["pid"]

    for process in instances:
        if process["pid"] == spotify_pid:
            continue
        terminate_process_tree(process["pid"])




# =========================================================
# TRAY
# =========================================================

def create_tray_image():
    pystray, Image, ImageDraw = load_tray_modules()

    if not pystray:
        return None

    try:
        if TRAY_ICON_FILE.is_file():
            image = Image.open(TRAY_ICON_FILE).convert("RGBA")
            resample = getattr(Image, "Resampling", Image).LANCZOS
            return image.resize((64, 64), resample)
    except Exception as exc:
        log(f"Impossible de charger l'icône {TRAY_ICON_FILE.name}: {exc}", logging.WARNING)

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((3, 3, 61, 61), fill="#1ed760", outline="#0d6330", width=2)
    for box, width in [((14, 19, 51, 35), 4), ((17, 29, 49, 43), 4), ((20, 39, 46, 50), 3)]:
        draw.arc(box, 195, 335, fill="#102318", width=width)

    return image


def tray_status_label(item):
    status = get_status()
    return {"playing": "●  En lecture", "paused": "Ⅱ  En pause"}.get(status, "○  Spotify indisponible")


def tray_track_label(item):
    title, artist, _ = get_metadata()
    if not title:
        return "Aucun morceau affiché"
    name = f"{artist} — {title}" if artist else title
    name = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", name)
    return name[:57] + "…" if len(name) > 58 else name


def tray_play(icon, item):
    player_play()


def tray_pause(icon, item):
    player_pause()


def tray_next(icon, item):
    player_next()


def tray_restart(icon, item):
    restart_spotify()


def tray_quit(icon, item):
    global running
    running = False
    stop_event.set()
    try:
        icon.stop()
    except Exception as exc:
        log(f"Arrêt de l'icône impossible: {exc}", logging.WARNING)


def start_tray():
    global tray_icon

    pystray, Image, ImageDraw = load_tray_modules()

    if not pystray:
        return

    image = create_tray_image()
    if image is None:
        return

    menu = pystray.Menu(
        pystray.MenuItem("spotify_auto  •  by ARLU", None, enabled=False),
        pystray.MenuItem(tray_status_label, None, enabled=False),
        pystray.MenuItem(tray_track_label, None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("▶  Lecture", tray_play),
        pystray.MenuItem("Ⅱ  Pause", tray_pause),
        pystray.MenuItem("⏭  Morceau suivant", tray_next),
        pystray.MenuItem("↻  Redémarrer Spotify", tray_restart),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("✕  Quitter spotify_auto", tray_quit),
    )

    tray_icon = pystray.Icon(APP_NAME, image, BRAND, menu)
    try:
        tray_icon.run()
    except Exception as exc:
        log(f"Erreur de l'icône système: {exc}", logging.ERROR)




# =========================================================
# MONITEUR
# =========================================================

def monitor_loop():
    global running
    global spotify_player
    global spotify_pid

    last_player_check = 0

    while running:
        try:
            now = time.time()

            if (
                spotify_player is None
                or now - last_player_check > 5
            ):
                player = find_mpris_spotify()
                if player:
                    spotify_player = player
                last_player_check = now

            instances = monitor_instances()

            if not instances:
                if spotify_pid is None:
                    launch_spotify()

            check_for_ad()
            stop_event.wait(CHECK_INTERVAL)

        except KeyboardInterrupt:
            running = False
            break

        except Exception as exc:
            log(f"Erreur dans la boucle de surveillance: {exc}", logging.ERROR)
            stop_event.wait(1)


# =========================================================
# SIGNALS
# =========================================================

def signal_handler(signum, frame):
    global running
    running = False
    stop_event.set()


# =========================================================
# MAIN
# =========================================================

def main():
    global spotify_pid, spotify_player, running, monitor_thread, tray_thread
    configure_logging()
    log("Démarrage d'Auto Spotify.")

    if not ensure_system_dependencies() or not ensure_python_dependencies():
        log("Prérequis incomplets; consultez README.md.", logging.ERROR)
        return 1

    installation, _ = detect_spotify_installation()
    if installation is None:
        log("Spotify n'a pas été trouvé.", logging.ERROR)
        return 1

    running = True
    stop_event.clear()
    signal.signal(signal.SIGINT, signal_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, signal_handler)

    instances = get_spotify_main_processes()
    if instances:
        spotify_pid = close_extra_spotify_instances()
    else:
        with action_lock:
            _launch_spotify_locked()
    if python_module_available("pystray"):
        tray_thread = threading.Thread(target=start_tray, name="spotify-tray", daemon=False)
        tray_thread.start()
    monitor_thread = threading.Thread(target=monitor_loop, name="spotify-monitor", daemon=False)
    monitor_thread.start()

    try:
        while running and not stop_event.is_set():
            try:
                terminal_hud()
                if tray_icon is not None:
                    tray_icon.update_menu()
            except Exception as exc:
                log(f"Affichage du HUD impossible: {exc}", logging.WARNING)
            stop_event.wait(2)
    except KeyboardInterrupt:
        pass
    finally:
        running = False
        stop_event.set()
        log("Arrêt de spotify_auto : fermeture des instances Spotify.")
        try:
            kill_all_spotify_instances()
        except Exception as exc:
            log(f"Impossible de fermer toutes les instances Spotify : {exc}", logging.ERROR)
        if tray_icon is not None:
            try:
                tray_icon.stop()
            except Exception as exc:
                log(f"Arrêt de l'icône impossible: {exc}", logging.WARNING)
        for thread in (monitor_thread, tray_thread):
            if thread and thread.is_alive():
                thread.join(timeout=5)
        log("Auto Spotify arrêté.")
    return 0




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
            import psutil

            try:
                command_line = " ".join(psutil.Process(pid).cmdline())
            except psutil.Error:
                return None

            if str(APP_SCRIPT).lower() in command_line.lower():
                return pid

        else:
            args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")

            if str(APP_SCRIPT).encode() in args:
                return pid

    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass

    return None
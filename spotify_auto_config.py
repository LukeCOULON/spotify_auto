"""Configuration persistence for spotify_auto."""

import json
import os
from pathlib import Path


DEFAULTS = {
    "check_interval": 0.5,
    "ad_confirmation_time": 4.0,
    "player_timeout": 30.0,
    "launch_retries": 3,
    "launch_wait": 2.0,
    "metadata_restart_cooldown": 45.0,
    "auto_update": True,
}

DESCRIPTIONS = {
    "check_interval": "Intervalle de surveillance (secondes)",
    "ad_confirmation_time": "Durée de confirmation avant action sur une publicité (secondes)",
    "player_timeout": "Délai d'attente du lecteur (secondes)",
    "launch_retries": "Nombre de tentatives de lancement",
    "launch_wait": "Attente entre les tentatives de lancement (secondes)",
    "metadata_restart_cooldown": "Délai minimum entre deux redémarrages pour métadonnées absentes (secondes)",
    "auto_update": "Mise à jour automatique depuis GitHub",
}


def config_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AutoSpotify"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "auto-spotify"


def config_file() -> Path:
    return config_dir() / "config.json"


def load_config() -> dict:
    result = dict(DEFAULTS)
    path = config_file()
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return result
    if not isinstance(stored, dict):
        return result
    for key in DEFAULTS:
        if key in stored:
            result[key] = stored[key]
    return result


def save_config(config: dict) -> None:
    path = config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def coerce_value(key: str, value):
    if key not in DEFAULTS:
        raise ValueError(f"Paramètre inconnu : {key}")
    if isinstance(DEFAULTS[key], bool):
        if isinstance(value, bool):
            return value
        normalized = str(value).strip().lower()
        if normalized in ("1", "oui", "o", "true", "vrai", "y", "yes", "on"):
            return True
        if normalized in ("0", "non", "n", "false", "faux", "off"):
            return False
        raise ValueError(f"La valeur de {key} doit être oui/non.")
    if isinstance(DEFAULTS[key], int) and not isinstance(value, bool):
        try:
            converted = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"La valeur de {key} doit être un entier.")
    else:
        try:
            converted = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"La valeur de {key} doit être numérique.")
    limits = {
        "check_interval": (0.1, 60.0),
        "ad_confirmation_time": (0.0, 300.0),
        "player_timeout": (1.0, 300.0),
        "launch_retries": (1.0, 20.0),
        "launch_wait": (0.0, 60.0),
        "metadata_restart_cooldown": (0.0, 3600.0),
    }
    low, high = limits[key]
    if not low <= converted <= high:
        raise ValueError(f"{key} doit être compris entre {low:g} et {high:g}.")
    return converted

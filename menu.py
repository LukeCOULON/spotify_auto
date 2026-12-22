#!/usr/bin/env python3
"""Menu interactif de gestion des processus Spotify et Spotify Auto."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import time

try:
    import psutil
except ImportError:
    print("Dépendance manquante : installez psutil avec 'python -m pip install psutil'.")
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent
APP = ROOT / "spotify_auto.pyw"
IS_WINDOWS = os.name == "nt"


def python_executable() -> Path:
    candidates = ([ROOT / ".venv" / "Scripts" / "pythonw.exe", ROOT / ".venv" / "Scripts" / "python.exe"]
                  if IS_WINDOWS else [ROOT / ".venv" / "bin" / "python"])
    return next((p for p in candidates if p.is_file()), Path(sys.executable))


def instances() -> tuple[list[psutil.Process], list[psutil.Process]]:
    spotify, auto = [], []
    for proc in psutil.process_iter(["pid", "name", "cmdline", "memory_info"]):
        try:
            name = (proc.info["name"] or "").lower()
            args = [str(x) for x in (proc.info["cmdline"] or [])]
            # Ne jamais confondre les scripts de gestion avec le compagnon lui-même.
            if any(Path(arg).name.lower() == "spotify_auto.pyw" for arg in args):
                auto.append(proc)
            elif name in {"spotify", "spotify.exe"} or (name.startswith("spotify") and name.endswith(".exe")):
                spotify.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return sorted(spotify, key=lambda p: p.pid), sorted(auto, key=lambda p: p.pid)


def display() -> tuple[list[psutil.Process], list[psutil.Process]]:
    spotify, auto = instances()
    print("\n" + "═" * 64)
    print("  SPOTIFY AUTO  /  GESTION DES INSTANCES")
    print("═" * 64)
    for label, group in (("Spotify", spotify), ("Spotify Auto", auto)):
        print(f"\n  {label} : {len(group)} instance(s)")
        if not group:
            print("    Aucune instance détectée")
        for i, proc in enumerate(group, 1):
            try:
                mem = proc.memory_info().rss / 1024**2
                print(f"    [{i}] PID {proc.pid:<8} RAM {mem:>7.1f} Mo  {proc.name()}")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                print(f"    [{i}] PID {proc.pid} (inaccessible)")
    print("\n  1  Actualiser                 2  Démarrer Spotify Auto")
    print("  3  Arrêter Spotify Auto      4  Redémarrer Spotify Auto")
    print("  5  Fermer une instance Spotify")
    print("  6  Informations sur les processus Spotify")
    print("  0  Quitter le menu (sans arrêter Spotify Auto)")
    return spotify, auto


def stop_process(proc: psutil.Process, force: bool = False) -> bool:
    """Arrête un processus, en évitant les erreurs de réutilisation de PID."""
    pid = proc.pid
    try:
        if not proc.is_running() or proc.status() == psutil.STATUS_ZOMBIE:
            return True
        proc.terminate()
        try:
            proc.wait(timeout=3)
            print(f"  PID {pid} arrêté.")
            return True
        except psutil.TimeoutExpired:
            if not force:
                print(f"  PID {pid} ne répond pas à l'arrêt normal.")
                return False
            print(f"  PID {pid} : tentative d'arrêt forcé...")
            proc.kill()
            try:
                proc.wait(timeout=3)
                print(f"  PID {pid} arrêté de force.")
                return True
            except psutil.TimeoutExpired:
                print(f"  PID {pid} reste actif après l'arrêt forcé.")
                return False
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        return True
    except psutil.AccessDenied:
        print(f"  PID {pid} : permission refusée (vérifie l'utilisateur propriétaire).")
        return False
    except psutil.Error as exc:
        print(f"  PID {pid} : {exc}")
        return False


def start_auto() -> None:
    _, running = instances()
    if running:
        print("  Spotify Auto est déjà lancé ; aucun doublon créé.")
        return
    if not APP.is_file():
        print("  Fichier spotify_auto.pyw introuvable.")
        return
    kwargs = {"cwd": str(ROOT), "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
              "stderr": subprocess.DEVNULL}
    if IS_WINDOWS:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kwargs["start_new_session"] = True
    try:
        child = subprocess.Popen([str(python_executable()), str(APP)], **kwargs)
        time.sleep(0.7)
        if child.poll() is not None:
            print("  Le compagnon s'est arrêté au démarrage. Consultez son journal.")
        else:
            print(f"  Démarrage demandé (PID {child.pid}).")
    except OSError as exc:
        print(f"  Échec du démarrage : {exc}")


def stop_auto() -> bool:
    _, running = instances()
    if not running:
        print("  Spotify Auto est déjà arrêté.")
        return True
    print(f"  Arrêt de {len(running)} instance(s) Spotify Auto...")
    failed = []
    for proc in running:
        if not stop_process(proc):
            failed.append(proc)
    if failed:
        print("  Certains processus résistent à l'arrêt normal.")
        if input("  Forcer l'arrêt de ces processus ? [o/N] ").strip().lower() == "o":
            for proc in failed:
                stop_process(proc, force=True)
    time.sleep(0.3)
    _, remaining = instances()
    if remaining:
        print("  Instance(s) toujours détectée(s) : " + ", ".join(str(p.pid) for p in remaining))
        return False
    print("  Toutes les instances Spotify Auto sont arrêtées.")
    return True


def close_one(spotify: list[psutil.Process]) -> None:
    if not spotify:
        print("  Aucune instance Spotify.")
        return
    choice = input("  Numéro de l'instance à fermer (Entrée pour annuler) : ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(spotify):
        print("  Annulé.")
        return
    proc = spotify[int(choice) - 1]
    if input(f"  Confirmer la fermeture du PID {proc.pid} ? [o/N] ").strip().lower() == "o":
        print("  Instance fermée." if stop_process(proc) else "  Échec de la fermeture.")



def main() -> int:
    try:
        while True:
            spotify, auto = display()
            choice = input("\n  Choix > ").strip()
            if choice == "0":
                return 0
            if choice == "1":
                continue
            if choice == "2":
                start_auto()
            elif choice == "3":
                stop_auto()
            elif choice == "4":
                if stop_auto():
                    start_auto()
            elif choice == "5":
                close_one(spotify)
            elif choice == "6":
                print("  Spotify utilise normalement plusieurs processus (audio, interface, GPU...).")
                print("  Ne ferme pas ces processus en pensant supprimer des instances en double.")
            else:
                print("  Choix inconnu.")
    except (KeyboardInterrupt, EOFError):
        print("\n  Menu fermé.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

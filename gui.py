#!/usr/bin/env python3
"""Interface graphique de gestion de spotify_auto."""

import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import venv

from error_log import append_error, error_log_path


BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / ".venv"
if os.name == "nt":
    VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
else:
    VENV_PYTHON = VENV_DIR / "bin" / "python"

if os.name == "nt":
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AutoSpotify"
else:
    DATA_DIR = Path.home() / ".local" / "share" / "auto-spotify"
LOG_FILE = DATA_DIR / "auto_spotify.log"
ERROR_LOG_FILE = error_log_path()
WINDOWS_NO_CONSOLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log_uncaught_exception(exception_type, exception, traceback_object):
    if issubclass(exception_type, KeyboardInterrupt):
        sys.__excepthook__(exception_type, exception, traceback_object)
        return
    append_error("Erreur non interceptée dans gui.py", exception, traceback_object)
    sys.__excepthook__(exception_type, exception, traceback_object)


sys.excepthook = log_uncaught_exception


def venv_dependencies_missing():
    result = subprocess.run(
        [
            str(VENV_PYTHON),
            "-c",
            "import customtkinter, psutil, filelock",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        creationflags=WINDOWS_NO_CONSOLE,
    )
    return result.returncode != 0


def install_venv_dependencies():
    if os.name == "nt":
        dependencies = [
            "psutil>=5.9",
            "filelock>=3.12",
            "pystray>=0.19",
            "Pillow>=9",
            "customtkinter>=5.2.2",
            "winrt-Windows.Foundation",
            "winrt-Windows.Foundation.Collections",
            "winrt-Windows.Media.Control",
        ]
        command = [str(VENV_PYTHON), "-m", "pip", "install", *dependencies]
    else:
        command = [
            str(VENV_PYTHON),
            "-m",
            "pip",
            "install",
            "-r",
            str(BASE_DIR / "requirements-linux.txt"),
        ]
    try:
        subprocess.run(
            command,
            check=True,
            creationflags=WINDOWS_NO_CONSOLE,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        append_error("Impossible d'installer les dépendances du .venv", exc)
        raise SystemExit(f"Impossible d'installer les dépendances du .venv : {exc}") from exc


if not VENV_PYTHON.is_file():
    venv.EnvBuilder(with_pip=True).create(str(VENV_DIR))

if not VENV_PYTHON.is_file():
    error = f"Interpréteur virtuel introuvable : {VENV_PYTHON}"
    append_error(error)
    raise SystemExit(error)

in_venv = Path(sys.prefix).resolve() == VENV_DIR.resolve()
venv_ready = os.environ.get("SPOTIFY_AUTO_GUI_VENV_READY") == "1"

if not in_venv:
    if venv_dependencies_missing():
        install_venv_dependencies()
    environment = os.environ.copy()
    environment["SPOTIFY_AUTO_GUI_VENV_READY"] = "1"
    os.execve(
        str(VENV_PYTHON),
        [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
        environment,
    )

if venv_dependencies_missing():
    if venv_ready:
        error = "Dépendances GUI indisponibles dans le .venv après installation."
        append_error(error)
        raise SystemExit(error)
    install_venv_dependencies()
    environment = os.environ.copy()
    environment["SPOTIFY_AUTO_GUI_VENV_READY"] = "1"
    os.execve(
        str(VENV_PYTHON),
        [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
        environment,
    )

import tkinter as tk

import customtkinter as ctk
import psutil

from config import DESCRIPTIONS, coerce_value, load_config, save_config
from core import running_pid


PYTHON = VENV_PYTHON

APP_ICON = BASE_DIR / "Spotify_icon-icons.com_66783.png"

COLORS = {
    "background": "#F4F5F7",
    "sidebar": "#FFFFFF",
    "card": "#FFFFFF",
    "border": "#E5E7EB",
    "text": "#202124",
    "muted": "#777D87",
    "accent": "#555B66",
    "accent_hover": "#3F444D",
    "green": "#269B65",
    "red": "#D9534F",
}

SETTING_CATEGORIES = {
    "Surveillance et lecture": (
        "check_interval",
        "ad_confirmation_time",
        "player_timeout",
    ),
    "Relances du compagnon": (
        "launch_retries",
        "launch_wait",
        "metadata_restart_cooldown",
    ),
    "Mises à jour": ("auto_update",),
}


class SpotifyApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.title("Spotify auto — by ARLU")
        self.set_window_icon()
        self.geometry("1100x720")
        self.minsize(900, 600)
        self.configure(fg_color=COLORS["background"])
        self.config = load_config()
        self.entries = {}
        self._last_status_error = None
        self._last_launch_status_error = None
        self._cli_command_running = False
        self._cli_result_queue = queue.Queue()
        self.create_layout()
        self.show_page("dashboard")

    def report_callback_exception(self, exception_type, exception, traceback_object):
        self.show_dialog(
            "Erreur inattendue",
            str(exception),
            error=True,
            exception=exception,
            traceback_object=traceback_object,
        )

    def show_dialog(
        self,
        title,
        message,
        error=False,
        exception=None,
        traceback_object=None,
    ):
        if error:
            append_error(
                f"{title}: {message}",
                exception,
                traceback_object,
            )

        accent = COLORS["red"] if error else COLORS["green"]
        popup = ctk.CTkFrame(
            self,
            width=620,
            height=390,
            corner_radius=18,
            fg_color=COLORS["card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        popup.place(relx=0.5, rely=0.5, anchor="center")
        popup.lift()
        popup.pack_propagate(False)

        header = ctk.CTkFrame(popup, fg_color="transparent")
        header.pack(fill="x", padx=26, pady=(22, 14))
        ctk.CTkLabel(
            header,
            text="!" if error else "i",
            width=38,
            height=38,
            corner_radius=19,
            fg_color=accent,
            text_color="#FFFFFF",
            font=("Arial", 19, "bold"),
        ).pack(side="left", padx=(0, 12))
        ctk.CTkLabel(
            header,
            text=title,
            font=("Arial", 21, "bold"),
            text_color=COLORS["red"] if error else COLORS["text"],
        ).pack(side="left", anchor="center")

        message_box = ctk.CTkTextbox(
            popup,
            width=566,
            height=235,
            corner_radius=10,
            fg_color="#FAFAFB",
            text_color=COLORS["text"],
            border_width=1,
            border_color=COLORS["border"],
            wrap="word",
        )
        message_box.pack(fill="both", expand=True, padx=26, pady=(0, 16))
        message_box.insert("1.0", str(message))
        message_box.configure(state="disabled")

        def close_popup(_event=None):
            if popup.grab_current() == popup:
                popup.grab_release()
            popup.destroy()

        ctk.CTkButton(
            popup,
            text="Fermer",
            width=120,
            height=38,
            corner_radius=10,
            fg_color=accent,
            hover_color="#B93F3B" if error else COLORS["accent_hover"],
            command=close_popup,
        ).pack(anchor="e", padx=26, pady=(0, 20))
        popup.bind("<Escape>", close_popup)
        popup.grab_set()
        popup.focus_set()
        self.wait_window(popup)

    def show_confirmation(
        self,
        title,
        message,
        confirm_label="Confirmer",
        option_label=None,
        option_default=False,
    ):
        result = {"confirmed": False}
        option = (
            ctk.BooleanVar(master=self, value=option_default)
            if option_label
            else None
        )
        popup = ctk.CTkFrame(
            self,
            width=620,
            height=310,
            corner_radius=18,
            fg_color=COLORS["card"],
            border_width=1,
            border_color=COLORS["border"],
        )
        popup.place(relx=0.5, rely=0.5, anchor="center")
        popup.lift()
        popup.pack_propagate(False)
        ctk.CTkLabel(
            popup,
            text=title,
            font=("Arial", 21, "bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w", padx=26, pady=(24, 12))
        ctk.CTkLabel(
            popup,
            text=message,
            font=("Arial", 13),
            text_color=COLORS["muted"],
            justify="left",
            wraplength=560,
        ).pack(fill="x", padx=26, pady=(0, 12))
        if option is not None:
            ctk.CTkCheckBox(
                popup,
                text=option_label,
                variable=option,
                text_color=COLORS["text"],
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
            ).pack(anchor="w", padx=26, pady=(0, 12))

        def close_popup(confirmed=False):
            result["confirmed"] = confirmed
            if popup.grab_current() == popup:
                popup.grab_release()
            popup.destroy()

        buttons = ctk.CTkFrame(popup, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=26, pady=20)
        ctk.CTkButton(
            buttons,
            text="Annuler",
            width=120,
            height=38,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=lambda: close_popup(False),
        ).pack(side="right", padx=(10, 0))
        ctk.CTkButton(
            buttons,
            text=confirm_label,
            width=150,
            height=38,
            fg_color=COLORS["red"],
            hover_color="#B93F3B",
            command=lambda: close_popup(True),
        ).pack(side="right")
        popup.bind("<Escape>", lambda _event: close_popup(False))
        popup.grab_set()
        popup.focus_set()
        self.wait_window(popup)
        return result["confirmed"], option.get() if option is not None else None

    def set_window_icon(self):
        if not APP_ICON.is_file():
            return
        try:
            if os.name == "nt":
                icon_file = BASE_DIR / "Spotify_icon-icons.com_66783.ico"
                if not icon_file.is_file():
                    from PIL import Image

                    Image.open(APP_ICON).convert("RGBA").save(
                        icon_file,
                        format="ICO",
                        sizes=((256, 256), (64, 64), (32, 32), (16, 16)),
                    )
                self.iconbitmap(str(icon_file))
                return
            self._window_icon = tk.PhotoImage(file=str(APP_ICON))
            self.iconphoto(True, self._window_icon)
        except Exception as exc:
            append_error("Impossible de charger l'icône de l'interface", exc)
            print(f"Impossible de charger l'icône de l'interface : {exc}", file=sys.stderr)

    def create_layout(self):
        self.sidebar = ctk.CTkFrame(
            self, width=220, corner_radius=0, fg_color=COLORS["sidebar"]
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.content = ctk.CTkFrame(
            self, corner_radius=0, fg_color=COLORS["background"]
        )
        self.content.pack(side="right", fill="both", expand=True)

        ctk.CTkLabel(
            self.sidebar,
            text="♫  Spotify auto",
            font=("Arial", 23, "bold"),
            text_color=COLORS["text"],
        ).pack(padx=22, pady=(32, 45), anchor="w")

        self.nav_buttons = {}
        pages = [
            ("dashboard", "⌂   Tableau de bord"),
            ("launch", "▶   Lancement"),
            ("settings", "⚙   Paramètres"),
            ("processes", "▤   Processus"),
            ("logs", "☰   Journaux"),
        ]
        for page, label in pages:
            button = ctk.CTkButton(
                self.sidebar,
                text=label,
                height=44,
                anchor="w",
                corner_radius=10,
                fg_color="transparent",
                hover_color="#F0F1F3",
                text_color=COLORS["text"],
                font=("Arial", 14),
                command=lambda p=page: self.show_page(p),
            )
            button.pack(fill="x", padx=14, pady=4)
            self.nav_buttons[page] = button

        ctk.CTkLabel(
            self.sidebar,
            text="SPOTIFY AUTO  •  BY ARLU",
            font=("Arial", 10, "bold"),
            text_color=COLORS["muted"],
        ).pack(side="bottom", padx=20, pady=25, anchor="w")

    def show_page(self, page):
        for widget in self.content.winfo_children():
            widget.destroy()
        for key, button in self.nav_buttons.items():
            button.configure(fg_color="#ECEEF1" if key == page else "transparent")
        {
            "dashboard": self.dashboard_page,
            "launch": self.launch_page,
            "settings": self.settings_page,
            "processes": self.processes_page,
            "logs": self.logs_page,
        }[page]()

    def launch_page(self):
        self.create_header(
            "Lancement",
            "Démarrez, arrêtez ou redémarrez spotify_auto."
        )

        status_card = self.create_card(self.content)
        status_card.pack(fill="x", padx=35, pady=(10, 12))
        status_content = ctk.CTkFrame(status_card, fg_color="transparent")
        status_content.pack(fill="x", padx=24, pady=22)

        ctk.CTkLabel(
            status_content,
            text="État de spotify_auto",
            font=("Arial", 17, "bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w")
        self.launch_status_label = ctk.CTkLabel(
            status_content,
            text="Vérification...",
            font=("Arial", 14),
            text_color=COLORS["muted"],
        )
        self.launch_status_label.pack(anchor="w", pady=(12, 4))
        self.launch_pid_label = ctk.CTkLabel(
            status_content,
            text="PID : —",
            text_color=COLORS["muted"],
        )
        self.launch_pid_label.pack(anchor="w")

        actions = ctk.CTkFrame(status_content, fg_color="transparent")
        actions.pack(anchor="w", pady=(18, 0))
        ctk.CTkButton(
            actions,
            text="Démarrer",
            width=130,
            height=40,
            fg_color=COLORS["green"],
            hover_color="#1E8053",
            command=lambda: self.run_launch_command("start"),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            actions,
            text="Arrêter",
            width=130,
            height=40,
            fg_color=COLORS["red"],
            hover_color="#B93F3B",
            command=lambda: self.run_launch_command("stop"),
        ).pack(side="left", padx=8)
        ctk.CTkButton(
            actions,
            text="Redémarrer",
            width=130,
            height=40,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self.restart_launch_instance,
        ).pack(side="left", padx=8)

        output_card = self.create_card(self.content)
        output_card.pack(fill="both", expand=True, padx=35, pady=(12, 20))
        ctk.CTkLabel(
            output_card,
            text="Dernière opération",
            font=("Arial", 17, "bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w", padx=24, pady=(18, 8))
        self.launch_output = ctk.CTkTextbox(
            output_card,
            corner_radius=10,
            fg_color="#FAFAFB",
            text_color=COLORS["text"],
            border_width=1,
            border_color=COLORS["border"],
        )
        self.launch_output.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self.launch_output.insert("end", "Aucune opération lancée.")
        self.launch_output.configure(state="disabled")
        self.refresh_launch_status()

    def refresh_launch_status(self):
        if not hasattr(self, "launch_status_label"):
            return
        try:
            pid = running_pid()
            self._last_launch_status_error = None
        except Exception as error:
            if self._last_launch_status_error != str(error):
                append_error("Impossible de vérifier l'état du compagnon", error)
            self._last_launch_status_error = str(error)
            pid = None
        if pid:
            self.launch_status_label.configure(
                text="●  En cours d'exécution",
                text_color=COLORS["green"],
            )
            self.launch_pid_label.configure(text=f"PID : {pid}")
        else:
            self.launch_status_label.configure(
                text="●  Arrêté",
                text_color=COLORS["red"],
            )
            self.launch_pid_label.configure(text="PID : —")

    def set_launch_output(self, result):
        if not hasattr(self, "launch_output"):
            return
        output = (result.stdout or "").strip()
        error = (result.stderr or "").strip()
        text = "\n".join(part for part in (output, error) if part)
        self.launch_output.configure(state="normal")
        self.launch_output.delete("1.0", "end")
        self.launch_output.insert("end", text or f"Commande terminée (code {result.returncode}).")
        self.launch_output.configure(state="disabled")

    def _run_cli_async(self, action, *arguments, timeout, callback):
        if self._cli_command_running:
            self.show_dialog(
                "Opération en cours",
                "Veuillez attendre la fin de la commande en cours.",
            )
            return

        self._cli_command_running = True

        def run_command():
            try:
                result = subprocess.run(
                    [str(PYTHON), str(BASE_DIR / "cli.py"), action, *arguments],
                    cwd=BASE_DIR,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    creationflags=WINDOWS_NO_CONSOLE,
                )
            except (OSError, subprocess.SubprocessError, UnicodeError) as error:
                self._cli_result_queue.put((callback, None, error))
            else:
                self._cli_result_queue.put((callback, result, None))

        worker = threading.Thread(
            target=run_command,
            name="spotify-auto-gui-command",
            daemon=True,
        )
        try:
            worker.start()
        except RuntimeError as error:
            self._cli_command_running = False
            callback(None, error)
            return
        self.after(100, self._deliver_cli_result)

    def _deliver_cli_result(self):
        try:
            callback, result, error = self._cli_result_queue.get_nowait()
        except queue.Empty:
            self.after(100, self._deliver_cli_result)
            return

        self._cli_command_running = False
        callback(result, error)

    def run_launch_command(self, command):
        def on_complete(result, error):
            if error is not None:
                self.show_dialog(
                    "Erreur",
                    str(error),
                    error=True,
                    exception=error,
                )
            else:
                self.set_launch_output(result)
                if result.returncode != 0:
                    self.show_dialog(
                        "Erreur",
                        result.stderr or result.stdout or "La commande a échoué.",
                        error=True,
                    )
            self.after(500, self.refresh_launch_status)

        self._run_cli_async(command, timeout=30, callback=on_complete)

    def restart_launch_instance(self):
        def on_stopped(result, error):
            if error is not None:
                self.show_dialog(
                    "Erreur",
                    str(error),
                    error=True,
                    exception=error,
                )
            elif result.returncode != 0:
                self.show_dialog(
                    "Erreur",
                    result.stderr or result.stdout or "Impossible d'arrêter le compagnon.",
                    error=True,
                )
            else:
                self.after(1000, lambda: self.run_launch_command("start"))

        self._run_cli_async("stop", timeout=30, callback=on_stopped)

    def create_header(self, title, subtitle):
        header = ctk.CTkFrame(self.content, fg_color="transparent")
        header.pack(fill="x", padx=35, pady=(30, 20))
        ctk.CTkLabel(
            header,
            text=title,
            font=("Arial", 27, "bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text=subtitle,
            font=("Arial", 13),
            text_color=COLORS["muted"],
        ).pack(anchor="w", pady=(5, 0))

    def create_card(self, parent, **kwargs):
        return ctk.CTkFrame(
            parent,
            corner_radius=16,
            fg_color=COLORS["card"],
            border_width=1,
            border_color=COLORS["border"],
            **kwargs,
        )

    def dashboard_page(self):
        self.create_header("Tableau de bord", "Gérez votre instance Spotify Auto.")
        card = self.create_card(self.content)
        card.pack(fill="x", padx=35, pady=10)
        card_content = ctk.CTkFrame(card, fg_color="transparent")
        card_content.pack(fill="x", padx=24, pady=22)
        ctk.CTkLabel(
            card_content,
            text="État de l'instance",
            font=("Arial", 17, "bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w")
        self.status_label = ctk.CTkLabel(
            card_content, text="Vérification...", font=("Arial", 14),
            text_color=COLORS["muted"]
        )
        self.status_label.pack(anchor="w", pady=(12, 18))

        buttons = ctk.CTkFrame(card_content, fg_color="transparent")
        buttons.pack(anchor="w")
        ctk.CTkButton(
            buttons, text="Démarrer", width=120, height=40, corner_radius=10,
            fg_color=COLORS["green"], hover_color="#1E8053",
            command=lambda: self.run_command("start"),
        ).pack(side="left", padx=(0, 10))
        ctk.CTkButton(
            buttons, text="Arrêter", width=120, height=40, corner_radius=10,
            fg_color=COLORS["red"], hover_color="#B93F3B",
            command=lambda: self.run_command("stop"),
        ).pack(side="left", padx=5)
        ctk.CTkButton(
            buttons, text="Redémarrer", width=130, height=40, corner_radius=10,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            command=self.restart_instance,
        ).pack(side="left", padx=5)

        info = self.create_card(self.content)
        info.pack(fill="x", padx=35, pady=12)
        ctk.CTkLabel(
            info, text="Informations", font=("Arial", 17, "bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w", padx=22, pady=(18, 8))
        self.pid_label = ctk.CTkLabel(
            info, text="PID : —", text_color=COLORS["muted"]
        )
        self.pid_label.pack(anchor="w", padx=22, pady=(0, 18))
        self.refresh_status()

    def refresh_status(self):
        if not hasattr(self, "status_label"):
            return
        try:
            if not self.status_label.winfo_exists():
                return
        except Exception:
            return
        try:
            pid = running_pid()
            self._last_status_error = None
        except Exception as error:
            if self._last_status_error != str(error):
                append_error("Impossible de vérifier l'état de spotify_auto", error)
            self._last_status_error = str(error)
            pid = None
        if pid:
            self.status_label.configure(
                text="●  En cours d'exécution", text_color=COLORS["green"]
            )
            self.pid_label.configure(text=f"PID : {pid}")
        else:
            self.status_label.configure(text="●  Arrêté", text_color=COLORS["red"])
            self.pid_label.configure(text="PID : —")
        self.after(2000, self.refresh_status)

    def run_command(self, command):
        def on_complete(result, error):
            if error is not None:
                self.show_dialog(
                    "Erreur",
                    str(error),
                    error=True,
                    exception=error,
                )
            elif result.returncode != 0:
                self.show_dialog(
                    "Erreur",
                    result.stderr or result.stdout or "La commande a échoué.",
                    error=True,
                )
            else:
                self.after(500, self.refresh_status)

        self._run_cli_async(command, timeout=30, callback=on_complete)

    def restart_instance(self):
        def on_stopped(result, error):
            if error is not None:
                self.show_dialog(
                    "Erreur",
                    str(error),
                    error=True,
                    exception=error,
                )
            elif result.returncode != 0:
                self.show_dialog(
                    "Erreur",
                    result.stderr or result.stdout or "Impossible d'arrêter le compagnon.",
                    error=True,
                )
            else:
                self.after(1000, lambda: self.run_command("start"))

        self._run_cli_async("stop", timeout=30, callback=on_stopped)

    def create_settings_section(self, parent, title):
        section = self.create_card(parent)
        section.pack(fill="x", pady=8)
        ctk.CTkLabel(
            section,
            text=title,
            font=("Arial", 17, "bold"),
            text_color=COLORS["text"],
        ).pack(anchor="w", padx=22, pady=(17, 8))
        content = ctk.CTkFrame(section, fg_color="transparent")
        content.pack(fill="x", padx=16, pady=(0, 14))
        return content

    def create_settings_action(self, parent, text, command, color=None, width=155):
        color = color or COLORS["accent"]
        return ctk.CTkButton(
            parent,
            text=text,
            width=width,
            height=40,
            corner_radius=10,
            fg_color=color,
            hover_color="#B93F3B" if color == COLORS["red"] else COLORS["accent_hover"],
            command=command,
        )

    def settings_page(self):
        self.create_header(
            "Paramètres",
            "Réglages, commandes et maintenance de Spotify Auto.",
        )
        scroll = ctk.CTkScrollableFrame(
            self.content, fg_color="transparent", scrollbar_button_color="#C5C8CE"
        )
        scroll.pack(fill="both", expand=True, padx=35, pady=(0, 20))
        self.entries = {}

        categorized_keys = {
            key for keys in SETTING_CATEGORIES.values() for key in keys
        }
        categories = list(SETTING_CATEGORIES.items())
        uncategorized_keys = tuple(
            key for key in self.config if key not in categorized_keys
        )
        if uncategorized_keys:
            categories.append(("Autres", uncategorized_keys))

        for category, keys in categories:
            content = self.create_settings_section(scroll, category)
            for key in keys:
                if key not in self.config:
                    continue
                value = self.config[key]
                card = self.create_card(content)
                card.pack(fill="x", pady=5)
                row = ctk.CTkFrame(card, fg_color="transparent")
                row.pack(fill="x", padx=18, pady=13)
                left = ctk.CTkFrame(row, fg_color="transparent")
                left.pack(side="left", fill="x", expand=True)
                ctk.CTkLabel(
                    left,
                    text=DESCRIPTIONS.get(key, key),
                    font=("Arial", 14, "bold"),
                    text_color=COLORS["text"],
                ).pack(anchor="w")
                ctk.CTkLabel(
                    left,
                    text=key,
                    font=("Arial", 11),
                    text_color=COLORS["muted"],
                ).pack(anchor="w", pady=(3, 0))

                if isinstance(value, bool):
                    widget = ctk.BooleanVar(value=value)
                    ctk.CTkSwitch(
                        row,
                        text="",
                        variable=widget,
                        progress_color=COLORS["accent"],
                    ).pack(side="right")
                else:
                    widget = ctk.CTkEntry(
                        row,
                        width=130,
                        height=36,
                        corner_radius=9,
                        border_color=COLORS["border"],
                        fg_color="#FAFAFB",
                        text_color=COLORS["text"],
                    )
                    widget.insert(0, str(value))
                    widget.pack(side="right")
                self.entries[key] = widget

        ctk.CTkButton(
            scroll,
            text="Enregistrer les paramètres",
            height=43,
            corner_radius=11,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self.save_settings,
        ).pack(anchor="e", pady=(8, 14))

        controls = self.create_settings_section(scroll, "Commandes")
        control_actions = (
            ("Démarrer", lambda: self.run_command("start"), COLORS["green"]),
            ("Arrêter", lambda: self.run_command("stop"), COLORS["red"]),
            ("Redémarrer", self.restart_instance, COLORS["accent"]),
            ("État", lambda: self.run_settings_command("status"), COLORS["accent"]),
        )
        for index in range(0, len(control_actions), 2):
            row = ctk.CTkFrame(controls, fg_color="transparent")
            row.pack(anchor="w")
            for label, command, color in control_actions[index:index + 2]:
                self.create_settings_action(
                    row, label, command, color, width=155
                ).pack(side="left", padx=5, pady=5)

        maintenance = self.create_settings_section(
            scroll, "Mises à jour et diagnostic"
        )
        for label, command, args, width in (
            ("Vérifier les mises à jour", "update", ("--check",), 190),
            ("Mettre à jour", "update", (), 155),
            ("Diagnostic / réparation", "debug", (), 190),
        ):
            self.create_settings_action(
                maintenance,
                label,
                lambda action=command, options=args: self.run_settings_command(
                    action, *options
                ),
                width=width,
            ).pack(side="left", padx=5, pady=5)

        tools = self.create_settings_section(scroll, "Dossier et configuration")
        self.create_settings_action(
            tools, "Ouvrir le dossier du projet", self.open_project_folder, width=215
        ).pack(side="left", padx=5, pady=5)
        self.create_settings_action(
            tools,
            "Réinitialiser les paramètres",
            self.reset_settings,
            width=190,
        ).pack(side="left", padx=5, pady=5)

        removal = self.create_settings_section(scroll, "Désinstallation")
        ctk.CTkLabel(
            removal,
            text="Retire l'application et ses raccourcis. Vous pouvez conserver vos paramètres et journaux.",
            font=("Arial", 12),
            text_color=COLORS["muted"],
            wraplength=700,
            justify="left",
        ).pack(anchor="w", padx=8, pady=(0, 8))
        self.create_settings_action(
            removal,
            "Désinstaller Spotify Auto",
            self.uninstall_application,
            COLORS["red"],
            width=220,
        ).pack(anchor="w", padx=5, pady=5)

    def run_settings_command(self, action, *arguments):
        def on_complete(result, error):
            if error is not None:
                self.show_dialog(
                    "Erreur",
                    str(error),
                    error=True,
                    exception=error,
                )
                return

            output = (result.stdout or result.stderr or "").strip()
            if result.returncode != 0:
                self.show_dialog(
                    "Erreur",
                    output or f"La commande « {action} » a échoué.",
                    error=True,
                )
                return

            if action == "config" and arguments == ("--reset",):
                self.config = load_config()
                self.show_page("settings")
            self.show_dialog(
                "Commande terminée",
                output or f"La commande « {action} » a réussi.",
            )

        self._run_cli_async(
            action,
            *arguments,
            timeout=180,
            callback=on_complete,
        )

    def open_project_folder(self):
        try:
            if os.name == "nt":
                subprocess.Popen(["explorer", str(BASE_DIR)])
            else:
                opener = shutil.which("xdg-open")
                if opener is None:
                    raise FileNotFoundError("La commande xdg-open est introuvable.")
                subprocess.Popen([opener, str(BASE_DIR)])
            self.show_dialog("Dossier du projet", f"Ouverture de : {BASE_DIR}")
        except Exception as error:
            self.show_dialog("Erreur", str(error), error=True, exception=error)

    def reset_settings(self):
        confirmed, _ = self.show_confirmation(
            "Réinitialiser les paramètres ?",
            "Toutes les valeurs seront remplacées par les paramètres par défaut.",
            confirm_label="Réinitialiser",
        )
        if confirmed:
            self.run_settings_command("config", "--reset")

    def uninstall_application(self):
        confirmed, keep_config = self.show_confirmation(
            "Désinstaller Spotify Auto ?",
            "L'application et ses raccourcis seront supprimés. La fermeture de l'interface est nécessaire pour terminer.",
            confirm_label="Désinstaller",
            option_label="Conserver les paramètres et les journaux",
            option_default=True,
        )
        if not confirmed:
            return

        command = [str(PYTHON), str(BASE_DIR / "uninstall.py"), "--yes"]
        if keep_config:
            command.append("--keep-config")
        try:
            ERROR_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with ERROR_LOG_FILE.open("a", encoding="utf-8") as error_log:
                subprocess.Popen(
                    command,
                    cwd=BASE_DIR,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=error_log,
                    creationflags=(
                        subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                    ),
                    start_new_session=os.name != "nt",
                )
        except Exception as error:
            self.show_dialog("Erreur", str(error), error=True, exception=error)
            return
        self.destroy()

    def save_settings(self):
        new_config = self.config.copy()
        try:
            for key, widget in self.entries.items():
                value = widget.get()
                new_config[key] = coerce_value(key, value)
            save_config(new_config)
            self.config = new_config
            self.show_dialog(
                "Paramètres",
                "Les paramètres ont été enregistrés.",
            )
        except Exception as error:
            self.show_dialog("Erreur", str(error), error=True, exception=error)

    def processes_page(self):
        self.create_header("Processus", "Surveillez les processus liés à Spotify.")
        card = self.create_card(self.content)
        card.pack(fill="both", expand=True, padx=35, pady=10)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=18)
        ctk.CTkLabel(
            top, text="Processus actifs", font=("Arial", 17, "bold"),
            text_color=COLORS["text"]
        ).pack(side="left")
        ctk.CTkButton(
            top, text="Actualiser", width=100, height=34, corner_radius=9,
            command=self.refresh_processes
        ).pack(side="right")
        self.process_list = ctk.CTkTextbox(
            card, corner_radius=10, fg_color="#FAFAFB", text_color=COLORS["text"],
            border_width=1, border_color=COLORS["border"],
        )
        self.process_list.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.refresh_processes()

    def refresh_processes(self):
        self.process_list.configure(state="normal")
        self.process_list.delete("1.0", "end")
        found = False
        for process in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                name = process.info["name"] or ""
                cmdline = " ".join(process.info["cmdline"] or [])
                if "spotify" in name.lower() or "spotify" in cmdline.lower():
                    self.process_list.insert(
                        "end",
                        f"  PID : {process.info['pid']}\n  Nom : {name}\n"
                        f"  Commande : {cmdline[:180]}\n  {'─' * 45}\n",
                    )
                    found = True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        if not found:
            self.process_list.insert("end", "Aucun processus Spotify trouvé.")
        self.process_list.configure(state="disabled")

    def logs_page(self):
        self.create_header("Journaux", "Consultez les événements de Spotify Auto.")
        card = self.create_card(self.content)
        card.pack(fill="both", expand=True, padx=35, pady=10)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=15)
        ctk.CTkLabel(
            top, text="Journal d'activité", font=("Arial", 17, "bold"),
            text_color=COLORS["text"]
        ).pack(side="left")
        ctk.CTkButton(
            top, text="Actualiser", width=100, height=34, corner_radius=9,
            command=self.refresh_logs
        ).pack(side="right")
        self.log_box = ctk.CTkTextbox(
            card, corner_radius=10, fg_color="#FAFAFB", text_color=COLORS["text"],
            border_width=1, border_color=COLORS["border"], font=("Monospace", 12),
        )
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.refresh_logs()

    def refresh_logs(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        try:
            sections = []
            if LOG_FILE.exists():
                sections.append(
                    "=== Journal d'activité ===\n"
                    + LOG_FILE.read_text(encoding="utf-8", errors="replace")
                )
            else:
                sections.append("=== Journal d'activité ===\nAucun journal disponible.")
            if ERROR_LOG_FILE.exists():
                sections.append(
                    "=== Erreurs ===\n"
                    + ERROR_LOG_FILE.read_text(encoding="utf-8", errors="replace")
                )
            else:
                sections.append("=== Erreurs ===\nAucune erreur enregistrée.")
            self.log_box.insert("end", "\n\n".join(sections)[-30000:])
        except Exception as error:
            append_error("Impossible de lire les journaux", error)
            self.log_box.insert("end", f"Erreur : {error}")
        self.log_box.configure(state="disabled")


if __name__ == "__main__":
    app = SpotifyApp()
    app.mainloop()

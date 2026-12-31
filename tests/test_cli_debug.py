import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from types import SimpleNamespace

import cli


class CliDebugTests(unittest.TestCase):
    def test_debug_action_does_not_run_update(self):
        with (
            mock.patch("sys.argv", ["cli.py", "debug"]),
            mock.patch.object(cli, "debug_installation", return_value=0) as debug,
            mock.patch.object(cli, "auto_update", side_effect=AssertionError),
        ):
            self.assertEqual(cli.main(), 0)
        debug.assert_called_once_with()

    def test_stop_polls_running_pid_through_deferred_helper(self):
        output = io.StringIO()
        with (
            mock.patch("sys.argv", ["cli.py", "stop"]),
            mock.patch.object(cli, "current_running_pid", side_effect=[1234, None]) as get_pid,
            mock.patch.object(cli.os, "kill") as kill,
            mock.patch.object(cli.subprocess, "run") as run_subprocess,
            contextlib.redirect_stdout(output),
        ):
            result = cli.main()

        self.assertEqual(result, 0)
        self.assertIn("spotify_auto arrêté.", output.getvalue())
        self.assertEqual(get_pid.call_count, 2)
        if os.name != "nt":
            kill.assert_called_once_with(1234, cli.signal.SIGTERM)
        else:
            run_subprocess.assert_called_once()
            self.assertEqual(
                run_subprocess.call_args.kwargs["creationflags"],
                getattr(cli.subprocess, "CREATE_NO_WINDOW", 0),
            )

    def test_debug_reports_missing_dependencies_and_invalid_config(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            settings_file = root / "config.json"
            settings_file.write_text('{"check_interval": "invalid"}', encoding="utf-8")
            for relative_path in (
                "spotify_auto.pyw",
                "gui.py",
                "cli.py",
                "error_log.py",
                "Spotify_icon-icons.com_66783.png",
                ".venv/bin/python",
                "share/applications/spotify-auto.desktop",
                "config/autostart/spotify-auto.desktop",
            ):
                path = root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()

            modules = mock.Mock(
                side_effect=lambda name: name not in {"filelock", "customtkinter"}
            )
            output = io.StringIO()
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "XDG_DATA_HOME": str(root / "share"),
                        "XDG_CONFIG_HOME": str(root / "config"),
                    },
                ),
                mock.patch.object(cli, "PROJECT_DIR", root),
                mock.patch.object(cli, "APP_SCRIPT", root / "spotify_auto.pyw"),
                mock.patch.object(cli.sys, "prefix", str(root / ".venv")),
                mock.patch.object(cli, "module_available", modules),
                mock.patch.object(cli, "append_error") as append_error,
                mock.patch.object(cli, "check_python_import", return_value=(True, "")),
                mock.patch.object(cli, "config_file", return_value=settings_file),
                mock.patch.object(cli, "current_running_pid") as running_pid,
                mock.patch.object(
                    cli.shutil,
                    "which",
                    side_effect=lambda command: None
                    if command == "desktop-file-validate"
                    else f"/usr/bin/{command}",
                ),
                contextlib.redirect_stdout(output),
            ):
                result = cli.debug_installation(auto_fix=False)

            self.assertEqual(result, 1)
            self.assertIn("[ERREUR] Dépendance Python filelock", output.getvalue())
            self.assertIn("[ERREUR] Dépendance Python customtkinter", output.getvalue())
            self.assertIn("paramètres invalides : check_interval", output.getvalue())
            self.assertTrue(
                any(
                    call.args[0].startswith("[ERREUR] Dépendance Python filelock")
                    for call in append_error.call_args_list
                )
            )
            running_pid.assert_not_called()

    def test_debug_repairs_python_dependency_and_rechecks(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            settings_file = root / "config.json"
            settings_file.write_text("{}", encoding="utf-8")
            for relative_path in (
                "spotify_auto.pyw",
                "gui.py",
                "cli.py",
                "error_log.py",
                "Spotify_icon-icons.com_66783.png",
                ".venv/bin/python",
                "share/applications/spotify-auto.desktop",
                "config/autostart/spotify-auto.desktop",
                "home/.local/bin/spotify_auto",
            ):
                path = root / relative_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()

            repaired = False

            def available(module):
                return module != "customtkinter" or repaired

            def repair(repairs):
                nonlocal repaired
                self.assertEqual(repairs, {"python"})
                repaired = True
                return True, "réparations appliquées"

            output = io.StringIO()
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "XDG_DATA_HOME": str(root / "share"),
                        "XDG_CONFIG_HOME": str(root / "config"),
                    },
                ),
                mock.patch.object(cli, "PROJECT_DIR", root),
                mock.patch.object(cli, "APP_SCRIPT", root / "spotify_auto.pyw"),
                mock.patch.object(cli.sys, "prefix", str(root / ".venv")),
                mock.patch.object(cli, "module_available", side_effect=available),
                mock.patch.object(cli, "append_error"),
                mock.patch.object(cli, "check_python_import", return_value=(True, "")),
                mock.patch.object(cli, "config_file", return_value=settings_file),
                mock.patch.object(cli, "current_running_pid", return_value=None),
                mock.patch.object(cli, "repair_installation", side_effect=repair) as repair_call,
                mock.patch.object(
                    cli.shutil,
                    "which",
                    side_effect=lambda command: None
                    if command == "desktop-file-validate"
                    else f"/usr/bin/{command}",
                ),
                mock.patch.object(Path, "home", return_value=root / "home"),
                contextlib.redirect_stdout(output),
            ):
                result = cli.debug_installation()

            self.assertEqual(result, 0)
            repair_call.assert_called_once_with({"python"})
            self.assertIn("Tentative de réparation automatique", output.getvalue())
            self.assertIn("Diagnostic terminé : aucune erreur", output.getvalue())

    def test_linux_shortcut_repair_does_not_enable_autostart(self):
        root = Path("/tmp/spotify-auto-debug-test")
        installer = mock.Mock()
        installer.VENV_DIR = root / ".venv"
        installer.COMMAND_FILE = root / ".local/bin/spotify_auto"
        spec = mock.Mock()
        loader = mock.Mock()
        spec.loader = loader
        with (
            mock.patch.object(cli, "PROJECT_DIR", root),
            mock.patch.object(cli, "os", mock.Mock(name="posix")),
            mock.patch.object(
                cli.importlib.util, "spec_from_file_location", return_value=spec
            ),
            mock.patch.object(
                cli.importlib.util, "module_from_spec", return_value=installer
            ),
        ):
            success, _ = cli.repair_installation({"shortcuts"})

        self.assertTrue(success)
        installer.create_command.assert_called_once_with(root / ".venv/bin/python")
        installer.create_linux_shortcut.assert_called_once_with(
            installer.COMMAND_FILE,
            root / ".venv/bin/python",
            configure_autostart=False,
        )

    def test_linux_system_repair_uses_installer_package_detection(self):
        root = Path("/tmp/spotify-auto-system-repair-test")
        installer = mock.Mock()
        installer.VENV_DIR = root / ".venv"
        installer.distro_manager.return_value = "pacman"
        installer.system_packages.return_value = ["playerctl"]
        spec = mock.Mock()
        spec.loader = mock.Mock()
        with (
            mock.patch.object(cli, "PROJECT_DIR", root),
            mock.patch.object(cli, "os", SimpleNamespace(name="posix")),
            mock.patch.object(
                cli.importlib.util, "spec_from_file_location", return_value=spec
            ),
            mock.patch.object(
                cli.importlib.util, "module_from_spec", return_value=installer
            ),
        ):
            success, _ = cli.repair_installation({"system"})

        self.assertTrue(success)
        installer.distro_manager.assert_called_once_with()
        installer.system_packages.assert_called_once_with("pacman")
        installer.install_packages.assert_called_once_with("pacman", ["playerctl"])

    def test_windows_repair_installs_python_deps_and_skips_optional_autostart(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            venv_dir = root / ".venv"
            python = venv_dir / "Scripts/python.exe"
            pythonw = venv_dir / "Scripts/pythonw.exe"
            python.parent.mkdir(parents=True)
            python.touch()
            pythonw.touch()

            installer = mock.Mock()
            installer.VENV_DIR = venv_dir
            installer.DESKTOP_DIR = root / "Desktop"
            installer.PROGRAMS_DIR = root / "Start Menu/Programs"
            installer.SHORTCUT_NAME = "spotify auto - by ARLU.lnk"
            spec = mock.Mock()
            spec.loader = mock.Mock()
            with (
                mock.patch.object(cli, "PROJECT_DIR", root),
                mock.patch.object(cli, "os", SimpleNamespace(name="nt")),
                mock.patch.object(
                    cli.importlib.util, "spec_from_file_location", return_value=spec
                ),
                mock.patch.object(
                    cli.importlib.util, "module_from_spec", return_value=installer
                ),
            ):
                success, _ = cli.repair_installation({"python", "shortcuts"})

            self.assertTrue(success)
            installer.install_dependencies.assert_called_once_with(python)
            self.assertEqual(installer.create_windows_shortcut.call_count, 2)
            self.assertEqual(
                installer.create_windows_shortcut.call_args_list[0].args,
                (installer.DESKTOP_DIR / installer.SHORTCUT_NAME, pythonw),
            )
            self.assertEqual(
                installer.create_windows_shortcut.call_args_list[1].args,
                (installer.PROGRAMS_DIR / installer.SHORTCUT_NAME, pythonw),
            )


if __name__ == "__main__":
    unittest.main()

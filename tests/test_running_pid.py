import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import core


class RunningPidTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        root = Path(self.temporary_directory.name)
        self.pid_file = root / "spotify_auto.pid"
        self.pid_file.write_text("1234", encoding="utf-8")
        self.app_script = root / "spotify_auto.pyw"

        self.psutil = types.ModuleType("psutil")
        self.psutil.Error = type("Error", (Exception,), {})
        self.psutil.Process = mock.Mock()

    def call_running_pid(self):
        with (
            mock.patch.object(core, "PID_FILE", self.pid_file),
            mock.patch.object(core, "APP_SCRIPT", self.app_script),
            mock.patch.object(core, "os", SimpleNamespace(name="nt")),
            mock.patch.dict(sys.modules, {"psutil": self.psutil}),
            mock.patch.object(core.subprocess, "run", side_effect=AssertionError),
        ):
            return core.running_pid()

    def test_windows_running_pid_checks_process_command_line_without_powershell(self):
        process = mock.Mock()
        process.cmdline.return_value = [
            r"C:\Python\pythonw.exe",
            str(self.app_script),
        ]
        self.psutil.Process.return_value = process

        self.assertEqual(self.call_running_pid(), 1234)
        self.psutil.Process.assert_called_once_with(1234)
        process.cmdline.assert_called_once_with()

    def test_windows_running_pid_rejects_another_script(self):
        process = mock.Mock()
        process.cmdline.return_value = [
            r"C:\Python\pythonw.exe",
            r"C:\other\spotify_auto.pyw",
        ]
        self.psutil.Process.return_value = process

        self.assertIsNone(self.call_running_pid())

    def test_windows_running_pid_handles_a_process_that_disappeared(self):
        self.psutil.Process.side_effect = self.psutil.Error("process exited")

        self.assertIsNone(self.call_running_pid())


if __name__ == "__main__":
    unittest.main()

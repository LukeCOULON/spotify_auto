import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

import core
import updater


class SilentSubprocessTests(unittest.TestCase):
    def test_windows_core_commands_do_not_create_console_windows(self):
        with (
            mock.patch.object(core, "os", SimpleNamespace(name="nt")),
            mock.patch.object(
                core.subprocess,
                "run",
                return_value=mock.sentinel.result,
            ) as run,
        ):
            result = core.run_command(["taskkill", "/PID", "1234"])

        self.assertIs(result, mock.sentinel.result)
        self.assertEqual(
            run.call_args.kwargs["creationflags"],
            getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def test_git_commands_do_not_create_console_windows(self):
        with mock.patch.object(
            updater.subprocess,
            "run",
            return_value=mock.sentinel.result,
        ) as run:
            result = updater.git("status")

        self.assertIs(result, mock.sentinel.result)
        self.assertEqual(
            run.call_args.kwargs["creationflags"],
            getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )


if __name__ == "__main__":
    unittest.main()

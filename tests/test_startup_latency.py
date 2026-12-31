import unittest
from unittest import mock

import core


class StartupLatencyTests(unittest.TestCase):
    def test_main_starts_tray_and_monitor_without_waiting_for_media_session(self):
        started_threads = []

        class FakeThread:
            def __init__(self, target, name, daemon):
                self.name = name

            def start(self):
                started_threads.append(self.name)

            def is_alive(self):
                return False

            def join(self, timeout):
                raise AssertionError("inactive threads should not be joined")

        class FakeStopEvent:
            stopped = False

            def clear(self):
                self.stopped = False

            def is_set(self):
                return self.stopped

            def wait(self, timeout):
                self.stopped = True
                return True

            def set(self):
                self.stopped = True

        with (
            mock.patch.object(core, "running", False),
            mock.patch.object(core, "tray_icon", None),
            mock.patch.object(core, "monitor_thread", None),
            mock.patch.object(core, "tray_thread", None),
            mock.patch.object(core, "stop_event", FakeStopEvent()),
            mock.patch.object(core, "configure_logging"),
            mock.patch.object(core, "log"),
            mock.patch.object(core, "ensure_system_dependencies", return_value=True),
            mock.patch.object(core, "ensure_python_dependencies", return_value=True),
            mock.patch.object(core, "detect_spotify_installation", return_value=("windows", "spotify")),
            mock.patch.object(core, "get_spotify_main_processes", return_value=[]),
            mock.patch.object(core, "_launch_spotify_locked", return_value=True),
            mock.patch.object(core, "wait_for_mpris", side_effect=AssertionError),
            mock.patch.object(core, "python_module_available", return_value=True),
            mock.patch.object(core.threading, "Thread", FakeThread),
            mock.patch.object(core.signal, "signal"),
            mock.patch.object(core, "terminal_hud"),
            mock.patch.object(core, "kill_all_spotify_instances"),
        ):
            self.assertEqual(core.main(), 0)

        self.assertEqual(started_threads, ["spotify-tray", "spotify-monitor"])


if __name__ == "__main__":
    unittest.main()

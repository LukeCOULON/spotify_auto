import unittest
from unittest import mock

import core


class ProcessScanTests(unittest.TestCase):
    def test_monitor_cycle_enumerates_spotify_processes_once(self):
        instances = [{"pid": 1234, "ppid": 0}]

        class StopEvent:
            def is_set(self):
                return False

            def wait(self, timeout):
                core.running = False
                return False

        with (
            mock.patch.object(core, "running", True),
            mock.patch.object(core, "spotify_player", "spotify"),
            mock.patch.object(core, "spotify_pid", 1234),
            mock.patch.object(core, "stop_event", StopEvent()),
            mock.patch.object(
                core,
                "get_spotify_main_processes",
                return_value=instances,
            ) as get_processes,
            mock.patch.object(core, "find_mpris_spotify", return_value="spotify"),
            mock.patch.object(core, "check_for_ad"),
        ):
            core.monitor_loop()

        get_processes.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()

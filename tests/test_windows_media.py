import unittest
from types import SimpleNamespace
from unittest import mock

import core


class WindowsMediaCacheTests(unittest.TestCase):
    def setUp(self):
        core.windows_session_cache.__dict__.clear()

    def tearDown(self):
        core.windows_session_cache.__dict__.clear()

    def test_session_is_reused_within_cache_window(self):
        session = SimpleNamespace(source_app_user_model_id="Spotify.exe")
        manager = mock.Mock()
        manager.get_sessions.return_value = [session]
        manager_class = mock.Mock()

        with (
            mock.patch.object(core, "_windows_media_manager", return_value=manager_class),
            mock.patch.object(core, "_windows_async", return_value=manager) as request,
            mock.patch.object(core.time, "monotonic", side_effect=[10.0, 10.1]),
        ):
            first = core.windows_get_session()
            second = core.windows_get_session()

        self.assertIs(first, session)
        self.assertIs(second, session)
        request.assert_called_once_with(manager_class.request_async.return_value)

    def test_session_is_refreshed_after_cache_window(self):
        first_session = SimpleNamespace(source_app_user_model_id="Spotify")
        second_session = SimpleNamespace(source_app_user_model_id="Spotify")
        first_manager = mock.Mock()
        first_manager.get_sessions.return_value = [first_session]
        second_manager = mock.Mock()
        second_manager.get_sessions.return_value = [second_session]
        manager_class = mock.Mock()

        with (
            mock.patch.object(core, "_windows_media_manager", return_value=manager_class),
            mock.patch.object(
                core,
                "_windows_async",
                side_effect=[first_manager, second_manager],
            ),
            mock.patch.object(core.time, "monotonic", side_effect=[10.0, 10.6]),
        ):
            first = core.windows_get_session()
            second = core.windows_get_session()

        self.assertIs(first, first_session)
        self.assertIs(second, second_session)
        self.assertEqual(manager_class.request_async.call_count, 2)

    def test_failed_session_operation_invalidates_cached_session(self):
        session = mock.Mock()
        session.get_playback_info.side_effect = RuntimeError("session unavailable")
        core.windows_session_cache.checked_at = 10.0
        core.windows_session_cache.session = session

        with (
            mock.patch.object(core, "os", SimpleNamespace(name="nt")),
            mock.patch.object(core, "windows_get_session", return_value=session),
        ):
            self.assertIsNone(core.playerctl_command(["status"]))

        self.assertIsNone(core.windows_session_cache.checked_at)
        self.assertIsNone(core.windows_session_cache.session)

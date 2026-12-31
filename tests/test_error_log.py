import tempfile
import unittest
from pathlib import Path
from unittest import mock

import error_log


class ErrorLogTests(unittest.TestCase):
    def test_append_error_writes_timestamped_text_entry(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "auto_spotify_errors.txt"
            with mock.patch.object(error_log, "error_log_path", return_value=path):
                error_log.append_error("Erreur de test")

            content = path.read_text(encoding="utf-8")
            self.assertIn("Erreur de test", content)
            self.assertIn("[", content)
            self.assertTrue(content.endswith("\n\n"))

    def test_append_error_writes_exception_traceback(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "auto_spotify_errors.txt"
            with mock.patch.object(error_log, "error_log_path", return_value=path):
                try:
                    raise ValueError("exception de test")
                except ValueError as exception:
                    error_log.append_error(
                        "Erreur levée",
                        exception,
                        exception.__traceback__,
                    )

            content = path.read_text(encoding="utf-8")
            self.assertIn("ValueError: exception de test", content)
            self.assertIn("Traceback (most recent call last)", content)


if __name__ == "__main__":
    unittest.main()

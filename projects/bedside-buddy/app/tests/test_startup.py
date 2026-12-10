"""Regression coverage for first-run errors and protection of saved demo data."""

from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from server import main


class StartupTests(unittest.TestCase):
    def test_existing_database_is_rejected_before_password_prompt(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.sqlite"
            original = b"existing project data"
            path.write_bytes(original)
            output = StringIO()
            with (
                patch("sys.argv", ["server.py", "--init", "--db", str(path)]),
                patch("server.getpass.getpass") as password,
                redirect_stderr(output),
                self.assertRaises(SystemExit) as error,
            ):
                main()
            self.assertEqual(error.exception.code, 2)
            self.assertIn("Omit --init", output.getvalue())
            password.assert_not_called()
            self.assertEqual(path.read_bytes(), original)

    def test_short_password_returns_usage_error_without_creating_database(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.sqlite"
            output = StringIO()
            with (
                patch("sys.argv", ["server.py", "--init", "--db", str(path)]),
                patch("server.getpass.getpass", return_value="short"),
                redirect_stderr(output),
                self.assertRaises(SystemExit) as error,
            ):
                main()
            self.assertEqual(error.exception.code, 2)
            self.assertIn("at least 12 characters", output.getvalue())
            self.assertFalse(path.exists())

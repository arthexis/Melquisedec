import contextlib
import io
import sys
import unittest
from unittest.mock import patch

from melquisedec import cli


class CliTest(unittest.TestCase):
    def test_forwards_arguments_without_changing_them(self):
        args = ["verse", "Juan 3:16", "--translation", "spa-vbl"]
        with patch.object(sys, "argv", ["melquisedec", "bible", *args]), \
             patch.object(cli.os, "execv", side_effect=RuntimeError("exec")) as execute:
            with self.assertRaises(RuntimeError):
                cli.main()
        execute.assert_called_once_with(cli.BIBLE, [cli.BIBLE, *args])

    def test_missing_executable_is_an_error(self):
        with patch.object(sys, "argv", ["melquisedec", "bible"]), \
             patch.object(cli.os, "execv", side_effect=FileNotFoundError(2, "No such file")), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(), 1)

    def test_unknown_command_is_an_error(self):
        with patch.object(sys, "argv", ["melquisedec", "unknown"]), \
             contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                cli.main()
            self.assertEqual(error.exception.code, 2)

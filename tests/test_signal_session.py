"""Stopping a command whose processes may have exited already, whether or not anything has reaped them."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import unittest
from unittest import mock

import paths

assert str(paths.ROOT / "engine") in sys.path, f"{paths.ROOT}/engine is not on sys.path; importing paths puts it there"

from running import signal_session


class SignalSessionTests(unittest.TestCase):
    """What signal_session does about a session it cannot signal."""

    def exited(self) -> subprocess.Popen[bytes]:
        """A command that has exited and is not reaped until the test ends."""
        process = subprocess.Popen(["true"], start_new_session=True)
        self.addCleanup(process.wait)
        os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT)
        assert process.returncode is None, f"{process.pid} was reaped while waiting for it to exit"
        return process

    def test_a_command_that_exited_but_is_not_reaped_needs_no_signal(self) -> None:
        process = self.exited()
        signal_session(process, signal.SIGTERM)
        self.assertIsNone(process.returncode)
        self.assertEqual(process.wait(), 0)

    def test_a_command_running_as_someone_else_is_reported(self) -> None:
        process = self.exited()
        with mock.patch("os.killpg", side_effect=PermissionError), mock.patch("os.geteuid", return_value=os.geteuid() + 1):
            self.assertRaises(PermissionError, signal_session, process, signal.SIGTERM)
        self.assertIsNone(process.returncode)


if __name__ == "__main__":
    unittest.main()

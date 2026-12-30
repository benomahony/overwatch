"""A fixture watcher exits once its directory is gone, so a killed test run leaves no process behind."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import daemon_case
import test_follow

EXIT_SECONDS = 10


class FixtureWatcherTests(unittest.TestCase):
    def exit_code_without_its_directory(self, source: str, arguments: list[str]) -> int:
        """How the watcher ends when its directory goes after its first result, while it still waits for the test."""
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "watch.py"
            script.write_text(source)
            paths = [str(Path(directory) / name) for name in arguments]
            watcher = subprocess.Popen([sys.executable, str(script), *paths], stdout=subprocess.PIPE, text=True)
            self.addCleanup(watcher.wait)
            self.addCleanup(watcher.kill)
            assert watcher.stdout is not None, "the watcher started without its pipe"
            self.addCleanup(watcher.stdout.close)
            self.assertIn("RESULT:", watcher.stdout.readline())
        return watcher.wait(EXIT_SECONDS)

    def test_the_daemon_tests_watcher_exits_without_its_directory(self) -> None:
        self.assertEqual(self.exit_code_without_its_directory(daemon_case.WATCH, ["watcher.pid", "fixed"]), 0)

    def test_the_follow_tests_watcher_exits_without_its_directory(self) -> None:
        self.assertEqual(self.exit_code_without_its_directory(test_follow.WATCH, ["broken"]), 0)

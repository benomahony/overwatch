"""Editing .overwatch.json while the daemon runs: a watcher whose command or settings change is stopped and started on
the new ones before the next result is read, and a watcher whose settings did not change keeps running.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import sys
import unittest

import paths
import asking
import daemon
from daemon_case import DaemonCase
from daemons import eventually, is_running

assert str(paths.ROOT / "engine") in sys.path, f"{paths.ROOT / 'engine'} is not on sys.path {sys.path}; paths puts engine/ there so asking imports by name"

# A watch command that passes once and keeps watching.
PASSING = 'import time\nprint("RESULT: PASS", flush=True)\ntime.sleep(60)\n'


class ReconfiguredTests(DaemonCase):
    def test_a_changed_watch_command_restarts_its_watcher_on_the_new_one(self) -> None:
        self.serving(idle=10)
        first = self.watcher_pid()
        self.assertEqual(self.settled(), ["RESULT: FAIL"])
        self.override(argv=[sys.executable, "-c", PASSING])
        self.assertEqual(self.settled(), ["RESULT: PASS"])
        self.assertFalse(eventually(lambda: is_running(first), lambda running: not running))

    def test_a_changed_failure_pattern_restarts_its_watcher_reading_with_the_new_one(self) -> None:
        self.serving(idle=10)
        first = self.watcher_pid()
        [failing] = asking.latest(self.project, self.data, "settled")
        self.override(failed="PASS")
        [passing] = asking.latest(self.project, self.data, "settled")
        self.assertEqual((failing.failed, passing.failed, passing.summary), (True, False, "RESULT: FAIL"))
        self.assertNotEqual(self.watcher_pid(), first)

    def test_an_override_saved_unchanged_keeps_its_watcher_running(self) -> None:
        self.serving(idle=10)
        first = self.watcher_pid()
        self.assertEqual(self.settled(), ["RESULT: FAIL"])
        self.override()
        self.assertEqual(self.settled(), ["RESULT: FAIL"])
        self.assertEqual((self.watcher_pid(), is_running(first)), (first, True))

    def test_a_follower_hears_a_restarted_watcher_that_has_published_less_than_the_old_one(self) -> None:
        self.override(argv=[sys.executable, "-c", f'print("RESULT: FAIL", flush=True)\n{PASSING}'])
        self.serving(idle=10)
        self.assertEqual(self.settled(), ["RESULT: PASS"])
        generation, _ = asking.next_reports(self.project, self.data, 0, daemon.FOLLOW_SECONDS)
        self.assertEqual(generation, 2)
        self.override(argv=[sys.executable, "-c", PASSING])
        later, reports = asking.next_reports(self.project, self.data, generation, wait=5)
        self.assertGreater(later, generation)
        self.assertEqual([report.summary for report in reports or []], ["RESULT: PASS"])


if __name__ == "__main__":
    unittest.main()

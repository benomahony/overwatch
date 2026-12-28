"""Editing .overwatch.json while the daemon runs: a watcher whose command or settings change is stopped and started on
the new ones before the next result is read, a watcher whose settings did not change keeps running, and a custom watcher
starts and stops with its entry.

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
# The same, naming its process on its result.
NAMED = 'import os, time\nprint("RESULT: PASS", os.getpid(), flush=True)\ntime.sleep(60)\n'
# The settings that keep this machine's checkers out of the fixture project, as fixture_project gives them.
CHECKERS_OFF = {"zanity": {"enabled": False}, "git": {"enabled": False}}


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

    def test_a_follower_hears_a_restarted_watcher_that_has_published_no_more_than_the_old_one(self) -> None:
        self.serving(idle=10)
        generation, reports = asking.next_reports(self.project, self.data, 0, daemon.FOLLOW_SECONDS)
        self.assertEqual([report.summary for report in reports or []], ["RESULT: FAIL"])
        self.override(argv=[sys.executable, "-c", PASSING])
        later, reports = asking.next_reports(self.project, self.data, generation, wait=5)
        self.assertGreater(later, generation)
        self.assertEqual([report.summary for report in reports or []], ["RESULT: PASS"])

    def test_a_custom_watcher_added_mid_session_starts_and_stops_with_its_entry(self) -> None:
        self.serving(idle=10)
        self.assertEqual(self.settled(), ["RESULT: FAIL"])
        custom = {"argv": [sys.executable, "-c", NAMED], "summary": "^RESULT:.*$", "failed": "FAIL"}
        for gone in (CHECKERS_OFF, {**CHECKERS_OFF, "custom": {**custom, "enabled": False}}):
            with self.subTest(gone=gone):
                self.override(watchers={**CHECKERS_OFF, "custom": custom})
                [fixture, added] = asking.latest(self.project, self.data, "settled")
                self.assertEqual((fixture.name, added.name, added.failed), ("fixture", "custom", False))
                process = int(added.summary.split()[-1])
                self.assertTrue(is_running(process))
                self.override(watchers=gone)
                self.assertEqual(self.settled(), ["RESULT: FAIL"])
                self.assertFalse(eventually(lambda: is_running(process), lambda running: not running))


if __name__ == "__main__":
    unittest.main()

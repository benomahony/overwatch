"""How the daemon's clients wait for a result: each hears of one as it is published, and however many wait, they share
the searches for changed files and settings.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import sys
import threading
import unittest

import paths
import daemon
from client import ConfigurationError
from daemon_case import DaemonCase
from daemons import eventually
from lookout import Lookout

assert str(paths.ROOT / "engine") in sys.path, f"{paths.ROOT / 'engine'} is not on sys.path {sys.path}; paths puts engine/ there so daemon imports by name"

# How many clients wait at once, as a few sessions and an editor in one project do.
CLIENTS = 5
# Longer than any test runs, so a daemon that looks this rarely tells its clients only what it is told itself.
NEVER = 600.0
# How long a client may wait here, far longer than what it waits for takes.
WAIT = 25.0


class Project:
    """A project to search, which notes each search, and a clock that moves only when a test moves it."""

    def __init__(self) -> None:
        self.searches = 0
        self.problem = ""
        self.now = 100.0

    def search(self) -> None:
        self.searches += 1
        if self.problem:
            raise ConfigurationError(self.problem)

    def clock(self) -> float:
        return self.now


class LookoutTests(unittest.TestCase):
    def setUp(self) -> None:
        self.project = Project()
        self.lookout = Lookout(self.project.search, 2.0, self.project.clock)

    def test_clients_share_one_search_each_time_one_is_due(self) -> None:
        for later, searches in ((1.5, 0), (0.5, 1), (1.9, 1), (0.1, 2)):
            self.project.now += later
            for _ in range(CLIENTS):
                self.assertIsNone(self.lookout.look_when_due())
            self.assertEqual(self.project.searches, searches)

    def test_a_client_hears_why_the_shared_search_could_not_read_the_watchers(self) -> None:
        self.project.problem = "fix the JSON"
        self.project.now += 2.0
        self.assertEqual([self.lookout.look_when_due() for _ in range(CLIENTS)], ["fix the JSON"] * CLIENTS)
        self.assertEqual(self.project.searches, 1)

    def test_a_new_request_searches_again_whether_or_not_one_is_due(self) -> None:
        self.project.problem = "fix the JSON"
        self.assertEqual(self.lookout.wait_until(lambda: False, WAIT, lambda: None), "fix the JSON")
        self.project.problem = ""
        self.assertIsNone(self.lookout.wait_until(lambda: True, WAIT, lambda: None))

    def test_only_a_change_in_whether_the_watchers_can_be_read_is_announced(self) -> None:
        announced = []
        for problem in ("", "fix the JSON", "fix the JSON", ""):
            self.project.problem = problem
            self.lookout.look()
            announced.append(self.lookout.news.count)
        self.assertEqual(announced, [0, 1, 1, 2])


class WaitingTests(DaemonCase):
    def watched(self, look: float) -> daemon.Daemon:
        """A daemon that searches every look seconds while clients wait, whose fixture watcher has published its first,
        failing, result."""
        watched = daemon.Daemon(self.project, self.data, look)
        self.addCleanup(self.stop_watchers, watched)
        self.assertIsNone(watched.lookout.look())
        self.assertEqual(eventually(watched.generation, lambda count: count == 1), 1)
        return watched

    def stop_watchers(self, watched: daemon.Daemon) -> None:
        """Stops each watcher the daemon started."""
        for each in watched.watchings:
            each.stop()

    def waiting(self, watched: daemon.Daemon) -> list[tuple[threading.Thread, list[tuple[int, str | None]]]]:
        """Clients on threads of their own waiting for a second result, each with the list its answer goes in, once
        every one has made the search its request starts with."""
        searched = watched.lookout.searched
        clients = []
        for _ in range(CLIENTS):
            answers: list[tuple[int, str | None]] = []
            clients.append((threading.Thread(target=lambda into=answers: into.append(watched.published_after(1, WAIT))), answers))
            clients[-1][0].start()
            self.addCleanup(clients[-1][0].join, WAIT)
            searched = eventually(lambda: watched.lookout.searched, lambda latest, before=searched: latest > before)
        return clients

    def edit(self) -> None:
        """Saves a file of the project's that its watch command does not watch."""
        (self.project / "page.html").write_text("edited")

    def test_waiting_clients_hear_of_a_result_with_no_search_for_it(self) -> None:
        watched = self.watched(NEVER)
        clients = self.waiting(watched)
        searched = watched.lookout.searched
        self.let_it_pass()
        for client, answers in clients:
            client.join(WAIT / 2)
            self.assertEqual(answers, [(2, None)])
        self.assertEqual(watched.lookout.searched, searched)

    def test_waiting_clients_hear_the_check_of_an_edit_the_watch_command_missed(self) -> None:
        clients = self.waiting(self.watched(1.0))
        self.edit()
        for client, answers in clients:
            client.join(WAIT / 2)
            self.assertEqual(answers, [(2, None)])

    def test_waiting_clients_all_hear_that_the_watchers_cannot_be_read(self) -> None:
        clients = self.waiting(self.watched(1.0))
        self.unreadable_override()
        for client, answers in clients:
            client.join(WAIT / 2)
            [(generation, unreadable)] = answers
            self.assertEqual(generation, 1)
            self.assertIn(".overwatch.json", unreadable or "")


if __name__ == "__main__":
    unittest.main()

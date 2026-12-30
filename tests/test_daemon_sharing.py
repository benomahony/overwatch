"""Clients that reach a project's daemon as it stops or is replaced, in the orders spec/Daemon.tla allows: each is
answered, and a daemon is stopped for its release only by a client that found that very process outdated.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import os
import signal
import socket
import sys
import threading
import unittest

import paths
import client
from daemons import eventually, is_running, stop_daemons
from test_releases import ReleaseCase

assert str(paths.ROOT / "engine") in sys.path, f"{paths.ROOT / 'engine'} is not on sys.path; importing paths puts it there"

# A watch command that ignores SIGTERM, so its daemon takes as long to stop as it gives any watcher.
STUBBORN = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('RESULT: PASS', flush=True); time.sleep(60)"


class SharingTests(ReleaseCase):
    def test_a_client_that_asks_while_the_daemon_stops_is_answered_by_the_next(self) -> None:
        self.addCleanup(stop_daemons, self.data)
        self.override(argv=[sys.executable, "-c", STUBBORN])
        self.assertEqual(self.settled(), ["RESULT: PASS"])
        stopping = self.daemon_pid()
        os.kill(stopping, signal.SIGTERM)
        eventually(lambda: self.refuses_connections(), bool)
        self.assertTrue(is_running(stopping))
        self.assertIn("reports", client.ask(self.project, self.data, {"op": "latest"}))
        self.assertNotEqual(self.daemon_pid(), stopping)

    def test_a_client_whose_connection_closes_with_no_reply_asks_again(self) -> None:
        self.addCleanup(stop_daemons, self.data)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stopping:
            stopping.bind(client.socket_path(self.project, self.data))
            stopping.listen()

            def close_unanswered() -> None:
                """Takes one connection as a stopping daemon does, removing the socket before it closes it."""
                connection, _ = stopping.accept()
                self.remove_socket()
                connection.close()

            closing = threading.Thread(target=close_unanswered, daemon=True)
            closing.start()
            self.assertIn("reports", client.ask(self.project, self.data, {"op": "latest"}))
            closing.join()

    def test_a_daemon_another_client_has_replaced_is_not_stopped_again(self) -> None:
        self.addCleanup(stop_daemons, self.data)
        outdated = str(self.serving_release(self.release_of("0.0.1")))
        self.connect(self.project)
        replacement = self.daemon_pid()
        self.assertNotEqual(str(replacement), outdated)
        client.retire(self.project, self.data, outdated)
        self.assertEqual(client.ask(self.project, self.data, {"op": "latest"})["version"], client.engine_version())
        self.assertEqual(self.daemon_pid(), replacement)


if __name__ == "__main__":
    unittest.main()

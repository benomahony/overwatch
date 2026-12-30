"""How the daemon answers each way a host asks it: following results, HTTP over its socket, and connect.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import socket
import sys
import unittest
from pathlib import Path

import paths
import client
import daemon
from daemon_case import DaemonCase
from daemons import stop_daemons

assert str(paths.ROOT / "engine") in sys.path, f"{paths.ROOT / 'engine'} is not on sys.path {sys.path}; paths puts engine/ there so client imports by name"


class RequestTests(DaemonCase):
    def follow(self, since: int, wait: float, cwd: Path | None = None) -> dict[str, object]:
        """The daemon's reply to a follow request for session s1, in cwd, the project unless given, after generation
        since, waiting at most wait seconds."""
        event = {**self.event("Follow", cwd), "integration": "claude"}
        reply = daemon.ask(self.project, self.data, {"op": "follow", "event": event, "since": since, "wait": wait})
        assert isinstance(reply, dict), f"the daemon replied {reply!r} to follow, not an object"
        return reply

    def test_follow_answers_each_new_result_as_a_hook_would_and_says_when_none_came(self) -> None:
        self.serving(idle=10)
        failing = self.follow(0, daemon.FOLLOW_SECONDS)
        self.assertIn("fixture ✗ RESULT: FAIL", failing["output"]["overwatch"]["status"])
        self.assertEqual(self.follow(failing["generation"], 0.5), {"generation": failing["generation"], "unchanged": True, "version": client.engine_version()})
        self.let_it_pass()
        passing = self.follow(failing["generation"], daemon.FOLLOW_SECONDS)
        self.assertIn("fixture ✓ RESULT: PASS", passing["output"]["overwatch"]["status"])
        self.assertGreater(passing["generation"], failing["generation"])

    def test_follow_and_changed_say_why_when_the_watchers_cannot_be_read(self) -> None:
        self.serving(idle=10)
        generation = self.follow(0, daemon.FOLLOW_SECONDS)["generation"]
        self.unreadable_override()
        self.assertIn(".overwatch.json", self.follow(generation, 0.5).get("error", ""))
        reply = daemon.ask(self.project, self.data, {"op": "changed", "since": generation, "wait": 0.5})
        self.assertIn(".overwatch.json", reply.get("error", ""))

    def test_follow_refuses_an_event_from_outside_the_daemons_project(self) -> None:
        self.serving(idle=10)
        self.assertIn("error", self.follow(0, 0.5, self.data))

    def http(self, request: bytes) -> tuple[bytes, dict[str, str], bytes]:
        """The status line, headers and body the project's daemon answers request with, raw HTTP sent over its socket."""
        path = client.socket_path(self.project, self.data)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.connect(path)
            connection.sendall(request)
            answer = connection.makefile("rb").read()
        head, _, body = answer.partition(b"\r\n\r\n")
        status, *lines = head.split(b"\r\n")
        headers = {name.strip().lower(): value.strip() for name, _, value in (line.decode().partition(":") for line in lines)}
        assert status.startswith(b"HTTP/1.1 "), f"the daemon answered {answer[:60]!r}, not HTTP"
        return status, headers, body

    def test_a_request_over_http_is_answered_over_http(self) -> None:
        self.serving(idle=10)
        body = json.dumps({"op": "latest"}).encode()
        status, headers, reply = self.http(b"POST / HTTP/1.1\r\nHost: overwatch\r\nContent-Type: application/json\r\n"
                                           + f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
        self.assertEqual((status, headers["content-type"], int(headers["content-length"])), (b"HTTP/1.1 200 OK", "application/json", len(reply)))
        self.assertIn("reports", json.loads(reply))

    def test_an_http_request_with_no_json_body_is_refused_as_a_bad_request(self) -> None:
        self.serving(idle=10)
        status, _, reply = self.http(b"POST / HTTP/1.1\r\nHost: overwatch\r\nContent-Length: 3\r\n\r\nnot")
        self.assertEqual(status, b"HTTP/1.1 400 Bad Request")
        self.assertIn("error", json.loads(reply))

    def test_connect_names_the_project_and_the_socket_of_its_running_daemon(self) -> None:
        self.addCleanup(stop_daemons, self.data)
        found = json.loads(self.connect(self.project))
        self.assertEqual(found, {"project": str(self.project), "socket": client.socket_path(self.project, self.data)})
        self.assertIn("reports", daemon.ask(self.project, self.data, {"op": "latest"}))

    def test_connect_names_nothing_outside_a_git_repository(self) -> None:
        self.assertEqual(json.loads(self.connect(self.data)), {})

    def test_connect_says_why_it_cannot_use_a_data_directory(self) -> None:
        reply = json.loads(self.connect(self.project, "relative"))
        self.assertIn("not an absolute path", reply["error"])


if __name__ == "__main__":
    unittest.main()

"""A project whose only watcher is a fixture script, with a data directory for its daemon, for the daemon's tests.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
from pathlib import Path

import paths
import client
import asking
import daemon
from daemons import eventually, fixture_project

# The fixture watcher: names its process, fails, then passes once the test lets it, and keeps running. It exits once its
# directory is gone, so a killed test run, which never lets it pass, leaves no process behind.
WATCH = textwrap.dedent(
    """
    import os, sys, time
    from pathlib import Path
    Path(sys.argv[1]).write_text(str(os.getpid()))
    print("RESULT: FAIL", flush=True)
    while not Path(sys.argv[2]).exists():
        if not Path(__file__).exists():
            sys.exit()
        time.sleep(0.05)
    print("RESULT: PASS", flush=True)
    time.sleep(60)
    """
)


class DaemonCase(unittest.TestCase):
    """The fixture project and data directory each daemon test starts from, and how a test finds the project's daemon
    and connects to it as a host does. It has no test of its own."""

    def setUp(self) -> None:
        """A git project whose .overwatch.json runs the fixture watcher, and a short private data directory, since a
        Unix socket's path is limited to about a hundred bytes."""
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.data = Path(tempfile.mkdtemp(dir="/tmp", prefix="ow")).resolve()
        self.addCleanup(shutil.rmtree, self.data)
        self.pid = Path(self.temporary.name) / "watcher.pid"
        self.fixed = Path(self.temporary.name) / "fixed"
        self.other = Path(self.temporary.name) / "other.py"
        self.result = Path(self.temporary.name) / "result.txt"
        self.parent = Path(self.temporary.name) / "parent.pid"
        script = Path(self.temporary.name) / "watch.py"
        script.write_text(WATCH)
        self.project = fixture_project(Path(self.temporary.name), [sys.executable, str(script), str(self.pid), str(self.fixed)], {"name": "fixture"})
        assert self.data.is_dir() and not any(self.data.iterdir()), f"data directory {self.data} does not start empty"

    def daemon_pid(self) -> int:
        """The process id the project's daemon wrote into the lock it holds."""
        lock = Path(client.socket_path(self.project, self.data)).with_suffix(".lock")
        return int(eventually(lambda: lock.read_text().strip() if lock.exists() else "", bool))

    def refuses_connections(self) -> bool:
        """Whether nothing listens at the project's socket, as while its daemon stops."""
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
            refused = probe.connect_ex(client.socket_path(self.project, self.data)) != 0
        assert probe.fileno() == -1, "the probe's socket was left open"
        return refused

    def remove_socket(self) -> None:
        """Removes the project's socket, as a daemon does while it stops."""
        path = Path(client.socket_path(self.project, self.data))
        path.unlink()
        assert not path.exists(), f"{path} is still there"

    def connect(self, cwd: Path, data: str | None = None) -> str:
        """What daemon.py connect prints for cwd, with data as its data directory, the test's unless given."""
        script = paths.ROOT / "engine" / "daemon.py"
        result = subprocess.run([sys.executable, str(script), "connect", str(cwd), "--data", data or str(self.data)],
                                capture_output=True, text=True, timeout=30, check=True)
        assert result.stdout.endswith("\n"), f"daemon.py connect printed {result.stdout!r}, not a line"
        return result.stdout

    def serving(self, idle: float) -> threading.Thread:
        """A daemon for the project on a thread of the test's, once its socket answers. When the test ends it stops,
        and its watchers with it, before the directories they write in are removed."""
        stopping = threading.Event()
        thread = threading.Thread(target=daemon.serve, args=(self.project, self.data, idle, stopping), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 20)
        self.addCleanup(stopping.set)
        eventually(lambda: Path(client.socket_path(self.project, self.data)).exists(), bool)
        return thread

    def summaries(self) -> list[str]:
        return [report.summary for report in asking.latest(self.project, self.data)]

    def watcher_pid(self) -> int:
        """The fixture watcher's process id, once it has started."""
        return int(eventually(lambda: self.pid.read_text() if self.pid.exists() else "", bool))

    def override(self, **fields: object) -> None:
        """Changes the project's .overwatch.json fields, as a person editing it mid-session would."""
        override = {**json.loads((self.project / ".overwatch.json").read_text()), **fields}
        (self.project / ".overwatch.json").write_text(json.dumps(override))
        assert all(override[name] == value for name, value in fields.items()), f"the override {override} lost {fields}"

    def settled(self) -> list[str]:
        return [report.summary for report in asking.latest(self.project, self.data, "settled")]

    def let_it_pass(self) -> None:
        """Tells the fixture watcher to print a passing build."""
        self.fixed.touch()

    def event(self, name: str, cwd: Path | None = None) -> dict[str, object]:
        """A hook event of this name from session s1 in cwd, the project unless given, as a host sends it."""
        event = {"hook_event_name": name, "session_id": "s1", "cwd": str(cwd or self.project)}
        assert event["cwd"], f"event {name} has no cwd; give it the project's directory"
        return event

    def unreadable_override(self) -> None:
        """Makes the project's .overwatch.json something no JSON reader can read, as a half-saved edit would."""
        (self.project / ".overwatch.json").write_text("not json")
        assert (self.project / ".overwatch.json").read_text() == "not json", "the override was not replaced"

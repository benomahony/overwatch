"""Acceptance steps about the one daemon a codebase has: another client runs its checks, then a session joins it. Each
client gets the environment its host gives it, with a home directory of the test's own and nothing naming where the
daemon keeps its state, so they meet only where they would on a person's machine."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from daemons import stop_daemons
from github import git
from paths import ROOT

# How a session is told, as it starts, that the project's one check was failing already.
INHERITED = "inherited backlog in 1 checks"


class SharingSteps(unittest.TestCase):
    """The sharing steps of the acceptance world, which provides the project and its fixture directory."""

    fixture_root: Path
    project: Path

    def sharing_run(self, script: str, arguments: list[str], event: str, **added: str) -> dict[str, object]:
        """The JSON answer of script, one of the plugin's, given event on stdin, as a host with added in its
        environment runs it."""
        kept = {name: value for name, value in os.environ.items() if name not in ("OVERWATCH_DATA", "PLUGIN_DATA")}
        result = subprocess.run([sys.executable, str(ROOT / script), *arguments], input=event, text=True, capture_output=True, check=True,
                                env={**kept, "PATH": "/usr/bin:/bin", "HOME": str(self.fixture_root), **added}, timeout=30)
        output = json.loads(result.stdout)
        assert type(output) is dict, f"{script} answered {result.stdout[:80]}, not a JSON object"
        assert not result.stderr, f"{script} wrote to stderr: {result.stderr[-400:]}"
        return output

    def sharing_connect(self, directory: Path) -> str:
        """The socket Claude Code and Neovim are given for directory, by the command both run to find its daemon."""
        found = self.sharing_run("engine/daemon.py", ["connect", str(directory)], "")
        assert found.get("project") == str(directory.resolve()), f"connecting from {directory} found {found}"
        assert Path(str(found["socket"])).exists(), f"no daemon listens at {found['socket']}"
        return str(found["socket"])

    def sharing_session(self, directory: Path) -> dict[str, object]:
        """What a Codex session starting in directory is told, Codex naming a data folder of its own for the plugin."""
        event = json.dumps({"session_id": "sharing", "cwd": str(directory), "hook_event_name": "SessionStart"})
        own = self.fixture_root / "codex-plugin-data"
        output = self.sharing_run("integrations/codex.py", [], event, PLUGIN_DATA=str(own))
        assert not own.exists(), f"overwatch kept its state in {own}, where no other host looks"
        assert output, "the session was told nothing of the failing check"
        return output

    def sharing_client(self) -> None:
        """The project has one failing check, which notes each start, and an editor is connected to its daemon."""
        self.starts = self.fixture_root / "starts.txt"
        watch = f"import time\nopen({str(self.starts)!r}, 'a').write('started\\n')\nprint('RESULT: FAIL', flush=True)\ntime.sleep(60)\n"
        settings = {"name": "fixture", "argv": [sys.executable, "-c", watch], "summary": "^RESULT:.*$", "failed": "FAIL",
                    "watchers": {"zanity": {"enabled": False}, "git": {"enabled": False}}}
        (self.project / ".overwatch.json").write_text(json.dumps(settings))
        git(self.project, "add -A")
        git(self.project, "commit -q -m start")
        self.shared = self.fixture_root / ".cache" / "overwatch"
        self.addCleanup(stop_daemons, self.shared.resolve())
        self.socket = self.sharing_connect(self.project)
        assert (self.project / ".git").exists(), f"{self.project} is no repository"
        assert Path(self.socket).parent == self.shared.resolve(), f"the daemon listens at {self.socket}, outside {self.shared}"

    def sharing_joins(self) -> None:
        """A session starts in a directory inside the project."""
        inside = self.project / "source"
        inside.mkdir()
        self.told = self.sharing_session(inside)
        assert self.told, "the session was told nothing"
        assert inside.is_dir(), f"{inside} went missing"

    def sharing_same_daemon(self) -> None:
        """Both use the one daemon, whose check started once, and the session was told its result."""
        self.assertIn(INHERITED, json.dumps(self.told))
        self.assertEqual(self.sharing_connect(self.project), self.socket)
        self.assertEqual(len(list(self.shared.glob("daemon-*.lock"))), 1)
        self.assertEqual(self.starts.read_text().splitlines(), ["started"])

    def sharing_joins_worktree(self) -> None:
        """A session starts in another worktree of the same repository."""
        self.worktree = self.fixture_root / "worktree"
        git(self.project, f"worktree add -q {self.worktree}")
        self.told = self.sharing_session(self.worktree)
        assert (self.worktree / ".git").is_file(), f"{self.worktree} is no worktree"
        assert self.told, "the session was told nothing"

    def sharing_own_daemon(self) -> None:
        """The worktree's checks run in a daemon of its own, on its own files."""
        self.assertIn(INHERITED, json.dumps(self.told))
        self.assertNotEqual(self.sharing_connect(self.worktree), self.socket)
        self.assertEqual(len(list(self.shared.glob("daemon-*.lock"))), 2)
        self.assertEqual(self.starts.read_text().splitlines(), ["started", "started"])

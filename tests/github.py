"""A git project whose branch tracks one on GitHub, and a fake gh on PATH that answers for it from files, for the tests
of the ci checker.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path

ADDRESS = "https://github.com/octo/demo"
# What the fake gh does: logs the call, then fails as the file named fail says, or prints the answer to the command.
FAKE_GH = """#!/bin/sh
cd {answers}
echo "$*" >> calls
if [ -s fail ]; then cat fail >&2; exit 1; fi
cat "$1-$2.json"
"""


def run(number: int, workflow: str, conclusion: str, commit: str) -> dict[str, object]:
    """One completed run as gh run list gives it; a higher number is a later run."""
    assert 0 < number < 60, f"run {number} has no minute of its own to start in"
    assert commit, f"run {number} of {workflow} is on no commit"
    return {"databaseId": number, "attempt": 1, "workflowName": workflow, "workflowDatabaseId": sum(workflow.encode()),
            "conclusion": conclusion, "headSha": commit, "event": "push", "createdAt": f"2026-12-21T10:{number:02d}:00Z",
            "url": f"{ADDRESS}/actions/runs/{number}"}


class GitHub:
    """What the fake gh answers with, kept in directory."""

    def __init__(self, directory: Path) -> None:
        self.answers = directory / "answers"
        self.bin = directory / "bin"
        self.answers.mkdir()
        self.bin.mkdir(exist_ok=True)
        gh = self.bin / "gh"
        gh.write_text(FAKE_GH.format(answers=shlex.quote(str(self.answers))))
        gh.chmod(0o755)
        self.reports([])
        assert os.access(gh, os.X_OK), f"the fake gh {gh} is not executable"

    def write(self, name: str, value: object) -> None:
        """Replaces one answer in a single step, since the checker may be reading it."""
        assert name in ("run-list", "run-view", "workflow-list"), f"the checker never asks gh for {name}"
        partial = self.answers / f"{name}.partial"
        partial.write_text(json.dumps(value))
        partial.replace(self.answers / f"{name}.json")
        assert not partial.exists(), f"{partial} was left behind"

    def reports(self, runs: list[dict[str, object]], jobs: dict[str, str] | None = None) -> None:
        """GitHub now lists these runs, every failing one with these jobs and their conclusions."""
        given = {"build": "success", "unit": "failure"} if jobs is None else jobs
        self.write("run-view", {"jobs": [{"name": name, "conclusion": conclusion} for name, conclusion in given.items()]})
        self.write("workflow-list", [{"id": number} for number in {each["workflowDatabaseId"] for each in runs}])
        self.write("run-list", runs)
        assert (self.answers / "run-list.json").is_file(), "the runs were not written"
        assert len({each["databaseId"] for each in runs}) == len(runs), f"runs {runs} repeat a number"

    def fails(self, message: str) -> None:
        """Every gh command now fails, saying message; none does when it is empty."""
        (self.answers / "fail").write_text(message)
        assert (self.answers / "fail").read_text() == message, "the failure was not written"
        assert "\0" not in message, "gh prints text"

    def calls(self) -> list[str]:
        """The arguments of every gh command run so far."""
        log = self.answers / "calls"
        lines = log.read_text().splitlines() if log.exists() else []
        assert all(lines), f"gh was called with no arguments in {lines}"
        assert not lines or log.is_file(), f"{log} is no file"
        return lines


def git(project: Path, command: str) -> str:
    """What git prints in project for command, its arguments as a shell reads them, whatever this machine's own git
    configuration says."""
    assert project.is_dir(), f"{project} is not a directory"
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    result = subprocess.run(["git", *identity, *shlex.split(command)], cwd=project, capture_output=True, text=True, check=True, timeout=30)
    assert result.returncode == 0, f"git {command} exited with {result.returncode}"
    return result.stdout.strip()


def track_github(project: Path) -> str:
    """Commits everything in project on main, set to track main on GitHub, and returns the commit."""
    git(project, "checkout -q -B main")
    git(project, "add -A")
    git(project, "commit -q --allow-empty -m start")
    git(project, f"remote add origin {ADDRESS}.git")
    git(project, "update-ref refs/remotes/origin/main HEAD")
    git(project, "branch -q --set-upstream-to=origin/main")
    head = git(project, "rev-parse HEAD")
    assert len(head) == 40, f"{project} is at {head!r}, not a commit"
    assert git(project, "rev-parse --abbrev-ref @{upstream}") == "origin/main", f"{project} does not track main"
    return head

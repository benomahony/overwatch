"""The ci checker: what it reads from GitHub Actions, and what a session is told of it and guarded by.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import paths
import ci
import discovery
from daemons import eventually, stop_daemons
from github import ADDRESS, GitHub, git, run, track_github

CHECKER = paths.ROOT / "engine" / "ci.py"
assert CHECKER.is_file(), f"{paths.ROOT} holds no ci checker to test"

OLD, NEW = "a" * 40, "b" * 40


class ReadingTests(unittest.TestCase):
    """What the checker prints for what gh answers."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name).resolve()
        self.github = GitHub(directory)
        self.project, self.data = directory / "project", directory / "data"
        self.project.mkdir()
        self.data.mkdir(mode=0o700)
        git(self.project, "init -q")
        track_github(self.project)

    def read(self, interval: str = "60") -> list[str]:
        """The lines of the first reading the checker prints, which its summary line ends; the checker is then stopped."""
        env = {**os.environ, "PATH": f"{self.github.bin}:{os.environ['PATH']}", "OVERWATCH_DATA": str(self.data), "OVERWATCH_CI_INTERVAL": interval}
        lines: list[str] = []
        with subprocess.Popen([sys.executable, str(CHECKER)], cwd=self.project, env=env, stdout=subprocess.PIPE, text=True) as checker:
            assert checker.stdout is not None, "the checker was started with no pipe to read"
            for line in checker.stdout:
                lines.append(line.rstrip("\n"))
                if not line.startswith("CI failure "):
                    break
            checker.terminate()
        self.assertTrue(all(lines), lines)
        return lines

    def test_every_workflow_passing_is_one_line(self) -> None:
        self.github.reports([run(1, "CI", "success", NEW), run(2, "Bench", "success", NEW)])
        self.assertEqual(self.read(), ["CI passed on main: Bench, CI"])

    def test_a_workflow_that_fails_beside_a_passing_one_is_named_with_its_job_and_run(self) -> None:
        # zanity's releases v0.7.37 to v0.7.43: CI passed on each commit, and Bench, dispatched later, failed.
        self.github.reports([run(1, "CI", "success", NEW), {**run(2, "Bench", "failure", NEW), "event": "workflow_dispatch"}],
                            {"prepare": "success", "JavaScript": "failure", "Go": "success"})
        self.assertEqual(self.read(), [f"CI failure {NEW[:12]} Bench / JavaScript {ADDRESS}/actions/runs/2", "CI failed on main: Bench"])

    def test_the_latest_run_of_each_workflow_decides(self) -> None:
        self.github.reports([run(1, "CI", "failure", OLD), run(2, "CI", "success", NEW)])
        self.assertEqual(self.read(), ["CI passed on main: CI"])

    def test_a_cancelled_run_leaves_the_verdict_before_it(self) -> None:
        self.github.reports([run(1, "CI", "failure", OLD), run(2, "CI", "cancelled", NEW)])
        self.assertEqual(self.read()[-1], "CI failed on main: CI")

    def test_a_pull_request_from_a_branch_of_the_same_name_is_left_out(self) -> None:
        self.github.reports([run(1, "CI", "success", OLD), {**run(2, "CI", "failure", NEW), "event": "pull_request"}])
        self.assertEqual(self.read(), ["CI passed on main: CI"])

    def test_a_workflow_since_removed_does_not_stay_red(self) -> None:
        self.github.reports([run(1, "Old", "failure", OLD), run(2, "CI", "success", NEW)])
        self.github.write("workflow-list", [{"id": run(2, "CI", "success", NEW)["workflowDatabaseId"]}])
        self.assertEqual(self.read(), ["CI passed on main: CI"])

    def test_a_run_that_failed_before_any_job_is_still_named(self) -> None:
        self.github.reports([run(1, "CI", "startup_failure", NEW)], {})
        self.assertEqual(self.read()[0], f"CI failure {NEW[:12]} CI / no job started {ADDRESS}/actions/runs/1")

    def test_runs_still_going_are_not_asked_for(self) -> None:
        self.assertEqual(self.read(), ["no completed CI runs on main"])
        self.assertIn("--status completed", self.github.calls()[0])

    def test_why_gh_failed_is_one_steady_line(self) -> None:
        for said, told in (("To get started with GitHub CLI, please run:  gh auth login\n", "gh is not logged in"),
                           ("HTTP 403: API rate limit exceeded for user ID 1. (https://api.github.com)\n", "rate limit is used up"),
                           ("error connecting to api.github.com\ncheck your internet connection\n", "error connecting")):
            with self.subTest(said=said):
                self.github.fails(said)
                line, = self.read("0.001")
                self.assertTrue(line.startswith("CI unavailable: ") and told in line, line)

    def test_an_answer_of_another_shape_is_unavailable(self) -> None:
        self.github.write("run-list", [{"databaseId": 1}])
        self.assertIn("CI unavailable: gh gave runs in a shape", self.read()[0])

    def test_a_restarted_checker_reuses_a_fresh_reading(self) -> None:
        first = self.read()
        asked = len(self.github.calls())
        self.github.reports([run(1, "CI", "success", NEW)])
        self.assertEqual((self.read(), len(self.github.calls())), (first, asked))
        self.assertEqual(self.read("0.001"), ["CI passed on main: CI"])

    def test_a_branch_that_tracks_nothing_on_github_asks_nothing(self) -> None:
        git(self.project, "branch -q --unset-upstream")
        self.assertEqual(self.read(), ["no GitHub branch to follow"])
        self.assertEqual(self.github.calls(), [])

    def test_remotes_are_read_in_every_form(self) -> None:
        for url in ("https://github.com/octo/demo.git", "https://github.com/octo/demo", "git@github.com:octo/demo.git",
                    "ssh://git@github.com/octo/demo.git", "ssh://git@ssh.github.com:443/octo/demo.git"):
            self.assertEqual(ci.repository_in(url), "github.com/octo/demo", url)
        for url in ("https://gitlab.com/octo/demo.git", "/srv/git/demo.git", "https://notgithub.com/octo/demo"):
            self.assertIsNone(ci.repository_in(url), url)

    def test_a_bad_interval_gives_the_default(self) -> None:
        self.assertEqual([ci.interval_of(given) for given in ("", "soon", "0", "-5", "nan", "inf")], [ci.INTERVAL_SECONDS] * 6)
        self.assertEqual(ci.interval_of("300"), 300)


class SessionTests(unittest.TestCase):
    """What a session hears of the runs through its project's real daemon, and when they guard its completion."""

    def setUp(self) -> None:
        # Under /tmp, since a Unix socket's path is limited to about a hundred bytes.
        temporary = tempfile.TemporaryDirectory(dir="/tmp", prefix="ow", ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.data = self.directory / "data"
        self.data.mkdir(mode=0o700)
        self.addCleanup(stop_daemons, self.data)
        self.project = self.directory / "project"
        self.project.mkdir()
        self.github = GitHub(self.directory)
        git(self.project, "init -q")
        self.configure()
        self.start = track_github(self.project)

    def configure(self, **gate: str) -> None:
        (self.project / ".overwatch.json").write_text(json.dumps({"gate": gate, "watchers": {
            "zanity": {"enabled": False}, "git": {"enabled": False}, "ci": {"env": {"OVERWATCH_CI_INTERVAL": "1"}, "settle": 0.3}}}))
        self.assertTrue((self.project / ".overwatch.json").is_file())

    def hook(self, name: str, tool: str = "", command: str = "") -> dict[str, object]:
        """The daemon's answer to one of the session's events."""
        event = {"hook_event_name": name, "session_id": "s", "cwd": str(self.project), "tool_name": tool,
                 "tool_input": {"command": command}, "integration": "test"}
        env = {**os.environ, "PATH": f"{self.github.bin}:{os.environ['PATH']}", "OVERWATCH_DATA": str(self.data)}
        ran = subprocess.run([sys.executable, str(paths.ROOT / "integrations" / "codex.py")], input=json.dumps(event), env=env,
                             capture_output=True, text=True, check=True, timeout=30)
        output = json.loads(ran.stdout)
        self.assertIn("overwatch", output, output)
        return output

    def told(self, output: dict[str, object]) -> str:
        """What output adds to the agent's context."""
        added = output.get("hookSpecificOutput", {})
        self.assertIsInstance(added, dict)
        return str(added.get("additionalContext", ""))

    def commit(self, name: str) -> str:
        """The session commits a new file in one shell step and the hook after it runs; returns the commit."""
        (self.project / name).write_text(name)
        git(self.project, "add -A")
        git(self.project, f"commit -q -m {name}")
        self.hook("PostToolUse", "Bash", f"git commit -m {name}")
        return git(self.project, "rev-parse HEAD")

    def hears(self, text: str) -> dict[str, object]:
        """The first answer that tells the agent text, asking as its turns go on."""
        output = eventually(lambda: self.hook("UserPromptSubmit"), lambda given: text in self.told(given))
        self.assertIn(text, self.told(output))
        return output

    def test_a_workflow_already_red_is_reported_once_and_never_guards(self) -> None:
        self.configure(inherited="block")
        self.github.reports([run(1, "CI", "success", self.start), run(2, "Bench", "failure", self.start)])
        started = self.told(self.hook("SessionStart"))
        self.assertIn(f"- Bench / unit on {self.start[:12]}: {ADDRESS}/actions/runs/2", started)
        self.assertIn("commits this session did not make", started)
        self.assertNotIn("Triage inventory", started)
        stopped = self.hook("Stop")
        self.assertNotIn("decision", stopped)
        self.assertEqual(self.told(stopped), "")

    def test_a_run_failing_on_a_commit_of_the_session_guards_until_it_commits_again(self) -> None:
        self.hook("SessionStart")
        made = self.commit("feature")
        self.assertNotIn("decision", self.hook("Stop"))
        self.github.reports([run(1, "CI", "failure", made)])
        heard = self.hears("CI failed on a commit this session made")
        self.assertTrue(heard["overwatch"]["waking"])
        self.assertEqual(self.hook("Stop")["decision"], "block")
        self.commit("fix")
        stopped = self.hook("Stop")
        self.assertNotIn("decision", stopped)
        self.assertEqual(self.told(stopped), "")

    def test_a_passing_rerun_releases_completion(self) -> None:
        self.hook("SessionStart")
        made = self.commit("feature")
        self.github.reports([run(1, "CI", "failure", made)])
        self.hears("CI failed on a commit this session made")
        self.github.reports([run(1, "CI", "success", made)])
        self.hears("CI passed on main: CI, after failing before")
        self.assertNotIn("decision", self.hook("Stop"))

    def test_a_late_workflow_is_heard_after_the_others_passed(self) -> None:
        self.hook("SessionStart")
        made = self.commit("release")
        self.github.reports([run(1, "CI", "success", made)])
        eventually(lambda: self.hook("UserPromptSubmit")["overwatch"]["status"], lambda status: "CI passed on main: CI" in status)
        self.github.reports([run(1, "CI", "success", made), {**run(2, "Bench", "failure", made), "event": "workflow_dispatch"}])
        self.hears(f"- Bench / unit on {made[:12]}")
        self.assertEqual(self.hook("Stop")["decision"], "block")

    def test_a_commit_rebased_after_it_was_made_is_still_the_sessions(self) -> None:
        self.hook("SessionStart")
        self.commit("feature")
        git(self.project, f"checkout -q --detach {self.start}")
        git(self.project, "commit -q --allow-empty -m theirs '--author=other <other@example.com>'")
        theirs = git(self.project, "rev-parse HEAD")
        git(self.project, "checkout -q main")
        git(self.project, f"rebase -q {theirs}")
        self.hook("PostToolUse", "Bash", "git pull --rebase")
        rebased = git(self.project, "rev-parse HEAD")
        self.github.reports([run(1, "CI", "failure", rebased)])
        self.hears("CI failed on a commit this session made")
        self.assertEqual(self.hook("Stop")["decision"], "block")

    def test_a_commit_another_process_made_never_guards(self) -> None:
        self.hook("SessionStart")
        git(self.project, "commit -q --allow-empty -m theirs")
        self.hook("UserPromptSubmit")
        self.github.reports([run(1, "CI", "failure", git(self.project, "rev-parse HEAD"))])
        heard = self.hears("commits this session did not make")
        self.assertFalse(heard["overwatch"]["waking"])
        self.assertNotIn("decision", self.hook("Stop"))

    def test_an_unreadable_ci_is_told_once_and_never_guards(self) -> None:
        self.github.fails("please run:  gh auth login\n")
        self.assertIn("gh is not logged in to GitHub", self.told(self.hook("SessionStart")))
        stopped = self.hook("Stop")
        self.assertNotIn("decision", stopped)
        self.assertEqual(self.told(stopped), "")

    def test_only_a_repository_with_a_github_remote_is_followed(self) -> None:
        self.assertTrue(discovery.has_remote(self.project, "github.com"))
        git(self.project, "remote set-url origin https://gitlab.com/octo/demo.git")
        self.assertFalse(discovery.has_remote(self.project, "github.com"))
        self.assertNotIn("ci", [watcher["name"] for watcher in discovery.find_watchers(self.project)])


if __name__ == "__main__":
    unittest.main()

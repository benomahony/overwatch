"""Acceptance steps about runs on GitHub Actions: a project that tracks a branch there, whose Bench workflow fails."""
from __future__ import annotations

import json
from pathlib import Path

from github import ADDRESS, GitHub, git, run, track_github


class CiSteps:
    """The CI steps of the acceptance world, which provides the project, its fixture directory and the hook."""

    fixture_root: Path
    project: Path

    def ci_project(self) -> None:
        """The project tracks a branch on GitHub, where no run has finished yet, and only the ci checker runs."""
        self.github = GitHub(self.fixture_root)
        settings = {"zanity": {"enabled": False}, "git": {"enabled": False}, "ci": {"env": {"OVERWATCH_CI_INTERVAL": "1"}, "settle": 0.3}}
        (self.project / ".overwatch.json").write_text(json.dumps({"watchers": settings}))
        self.commit = track_github(self.project)
        assert (self.fixture_root / "bin" / "gh").is_file(), "the fake gh is not on the hook's PATH"
        assert self.commit, f"{self.project} has no commit"

    def ci_already_red(self) -> None:
        """CI passed on the branch's commit and Bench, which ran after it, failed."""
        self.ci_project()
        self.ci_bench_fails()
        assert self.github.calls() == [], f"gh was asked {self.github.calls()} before the session started"
        assert self.commit, "no commit for Bench to fail on"

    def ci_bench_fails(self) -> None:
        """Bench fails in its unit job on the project's latest commit, on which CI passed."""
        self.commit = git(self.project, "rev-parse HEAD")
        self.github.reports([run(1, "CI", "success", self.commit), run(2, "Bench", "failure", self.commit)])
        assert len(self.commit) == 40, f"Bench failed on {self.commit!r}, not a commit"
        assert (self.github.answers / "run-list.json").is_file(), "GitHub lists no runs"

    def ci_session_commits(self) -> None:
        """The session starts with nothing failing, then commits a file."""
        self.ci_project()
        started = self.hook("SessionStart")
        (self.project / "feature.txt").write_text("feature\n")
        git(self.project, "add -A")
        git(self.project, "commit -q -m feature")
        committed = self.hook("PostToolUse", tool_name="Bash", tool_input={"command": "git commit -m feature"})
        assert started == {}, f"a clean session start was answered {started}"
        assert committed == {}, f"the commit was answered {committed}"

    def ci_session_runs(self) -> None:
        """The session starts, then tries to finish twice."""
        self.responses = [self.hook("SessionStart"), self.hook("Stop"), self.hook("Stop")]
        assert len(self.responses) == 3, f"{len(self.responses)} answers for three events"
        assert all(type(output) is dict for output in self.responses), f"answers {self.responses} are not all objects"

    def ci_failure_named(self, output: dict[str, object]) -> None:
        """output tells the agent the workflow, its failing job, the commit and the run's address."""
        told = json.dumps(output)
        assert f"Bench / unit on {self.commit[:12]}" in told, f"the failing workflow and job are not named: {output}"
        assert f"{ADDRESS}/actions/runs/2" in told, f"the run's address is missing: {output}"

    def ci_told_once_unguarded(self) -> None:
        """The first answer names the failure, and neither attempt to finish repeats it or is refused."""
        started, *stopped = self.responses
        self.ci_failure_named(started)
        assert "Triage inventory" not in json.dumps(started), f"the failure went to the inventory: {started}"
        assert stopped == [{}, {}], f"finishing was refused, or the failure repeated: {stopped}"

    def ci_run_fails(self) -> None:
        """Bench fails on the session's commit, and the session tries to finish until it hears of it."""
        self.ci_bench_fails()
        self.responses = []
        for _ in range(20):
            self.responses.append(self.hook("Stop"))
            if self.responses[-1]:
                break
        assert self.responses[-1], f"{len(self.responses)} attempts to finish never heard that Bench failed"
        assert len(self.responses) <= 20, f"{len(self.responses)} attempts to finish"

    def ci_failure_guards(self) -> None:
        """The refusal names the failure, and a commit that answers it lets the session finish."""
        refused = self.responses[-1]
        self.ci_failure_named(refused)
        assert refused.get("decision") == "block", f"the session could finish: {refused}"
        git(self.project, "commit -q --allow-empty -m fix")
        self.hook("PostToolUse", tool_name="Bash", tool_input={"command": "git commit -m fix"})
        assert self.hook("Stop") == {}, "the session cannot finish after committing a fix"

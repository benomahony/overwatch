#!/usr/bin/env python3
"""The ci checker's command: follows the GitHub Actions runs of the branch the checkout tracks, and prints what the
latest completed run of each workflow says whenever that changes.

It follows the upstream branch, not HEAD, which has no runs until it is on the remote. It asks again for as long as it
runs, since a workflow can start long after the others passed. Its output names no provider, so another provider's
checker can print the same lines: `CI failure COMMIT WORKFLOW / JOB URL` for each failing job, then one summary line.

Every problem in reading the runs is printed as `CI unavailable: ...`, which watchers.json lists as an environment
problem, so it is told once and guards nothing.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from client import data_root

INTERVAL_SECONDS = 60.0
# How long one git or gh command may take, in seconds, so a dead network never holds up the other checks for long.
COMMAND_SECONDS = 20
# How many of the branch's latest completed runs are read; a workflow with none among them is not followed.
RUN_LIMIT = 100
# How many digits of a commit a failure names.
COMMIT_DIGITS = 12
FAILED = frozenset({"failure", "timed_out", "startup_failure"})
# A cancelled or skipped run gives no verdict, so the one before it still stands.
VERDICTS = FAILED | {"success"}
# Runs of pull requests, whose branch can share the upstream branch's name when it comes from a fork.
PULL_REQUEST_EVENTS = frozenset({"pull_request", "pull_request_target", "pull_request_review", "pull_request_review_comment"})
RUN_FIELDS = "databaseId,attempt,workflowName,workflowDatabaseId,conclusion,headSha,event,createdAt,url"
# The host, owner and name in a remote's URL, in git's https, ssh and scp-like forms.
REMOTE_URL = re.compile(r"^(?:\w+://)?(?:[^@/]+@)?([^:/]+)(?::\d+)?[:/]([^/]+/[^/]+?)(?:\.git)?/?$")
HOSTS = {"github.com": "github.com", "ssh.github.com": "github.com"}


class Unavailable(Exception):
    """The runs could not be read; the message is one line saying why, the same each time for the same cause."""


@dataclass(frozen=True)
class Upstream:
    """The branch the checkout tracks: its repository on the host, as gh names one, and its name there."""
    repository: str
    branch: str


@dataclass(frozen=True)
class Run:
    """The latest completed run of one workflow."""
    id: int
    attempt: int
    workflow: str
    workflow_id: int
    failed: bool
    commit: str
    url: str


def output_of(argv: list[str]) -> str | None:
    """What a git command prints, without the final newline; None when it fails, as for a branch with no upstream."""
    assert argv[0] == "git", f"output_of was given {argv}; ask gh with answer_of, which says why it failed"
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=COMMAND_SECONDS, check=True, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    assert result.returncode == 0, f"{argv} exited with {result.returncode} yet passed its check"
    return result.stdout.rstrip("\n")


def repository_in(url: str) -> str | None:
    """The repository a remote's URL names, as gh takes one; None when it is not on GitHub."""
    found = REMOTE_URL.match(url)
    host = HOSTS.get(found.group(1).lower()) if found else None
    repository = f"{host}/{found.group(2)}" if found and host else None
    assert repository is None or repository.count("/") == 2, f"{url} gave {repository}, not HOST/OWNER/NAME"
    assert repository is None or not repository.endswith(".git"), f"{url} gave {repository}; leave out .git"
    return repository


def upstream_of() -> Upstream | None:
    """The branch HEAD's branch tracks on GitHub; None when HEAD is detached, tracks nothing or tracks another host."""
    head = output_of(["git", "symbolic-ref", "--quiet", "HEAD"])
    tracked = output_of(["git", "for-each-ref", "--format=%(upstream:remotename) %(upstream:remoteref)", head]) if head else None
    remote, _, reference = (tracked or "").partition(" ")
    url = output_of(["git", "remote", "get-url", remote]) if remote and reference else None
    repository = repository_in(url) if url else None
    upstream = Upstream(repository, reference.removeprefix("refs/heads/")) if repository else None
    assert upstream is None or upstream.branch, f"{head} tracks {tracked!r}, which names no branch"
    assert upstream is None or not upstream.branch.startswith("refs/"), f"{upstream.branch} is a full reference; give the branch's name"
    return upstream


def reason_for(stderr: str) -> str:
    """Why gh failed, as one line that is the same each time for the same cause."""
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    if "gh auth login" in stderr or "HTTP 401" in stderr:
        reason = "gh is not logged in to GitHub; run gh auth login"
    elif "rate limit" in stderr.lower():
        reason = "GitHub's API rate limit is used up; the runs are read again once it resets"
    else:
        reason = f"gh failed: {lines[0]}" if lines else "gh failed and said nothing"
    assert reason and "\n" not in reason, f"the reason {reason!r} is not one line"
    assert len(lines) <= len(stderr), f"{len(lines)} lines from {len(stderr)} characters"
    return reason


def answer_of(argv: list[str]) -> object:
    """The JSON value a gh command prints; Unavailable, saying why, when it gives none."""
    assert argv[0] == "gh" and "--json" in argv, f"answer_of was given {argv}; ask gh for JSON"
    env = {**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "NO_COLOR": "1"}
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=COMMAND_SECONDS, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as error:
        raise Unavailable(f"gh did not answer within {COMMAND_SECONDS}s") from error
    except OSError as error:
        raise Unavailable(f"gh could not start: {error.strerror}") from error
    if result.returncode != 0:
        raise Unavailable(reason_for(result.stderr))
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise Unavailable("gh printed no JSON") from error
    assert value is not None, f"{argv} answered null; gh gives a list or an object"
    return value


def latest_runs(upstream: Upstream) -> list[Run]:
    """The latest completed run with a verdict of each workflow on the upstream branch, by workflow name."""
    listed = answer_of(["gh", "run", "list", "--repo", upstream.repository, "--branch", upstream.branch,
                        "--status", "completed", "--limit", str(RUN_LIMIT), "--json", RUN_FIELDS])
    assert isinstance(listed, list), f"gh run list gave {type(listed).__name__}, not a list"
    latest: dict[int, Run] = {}
    for run in sorted(listed, key=lambda run: (run["createdAt"], run["databaseId"]), reverse=True):
        if run["event"] in PULL_REQUEST_EVENTS or run["conclusion"] not in VERDICTS:
            continue
        latest.setdefault(run["workflowDatabaseId"], Run(run["databaseId"], run["attempt"], run["workflowName"], run["workflowDatabaseId"],
                                                         run["conclusion"] in FAILED, run["headSha"], run["url"]))
    assert len(latest) <= len(listed), f"{len(listed)} runs gave {len(latest)} workflows"
    return sorted(latest.values(), key=lambda run: (run.workflow, run.workflow_id))


def active_workflows(upstream: Upstream) -> frozenset[int]:
    """The workflows that can still run, so one deleted or turned off while red does not stay red for good."""
    listed = answer_of(["gh", "workflow", "list", "--repo", upstream.repository, "--limit", str(RUN_LIMIT), "--json", "id"])
    assert isinstance(listed, list), f"gh workflow list gave {type(listed).__name__}, not a list"
    active = frozenset(workflow["id"] for workflow in listed)
    assert all(isinstance(each, int) for each in active), f"workflow ids {active} are not all numbers"
    return active


@lru_cache(maxsize=RUN_LIMIT)
def failing_jobs(repository: str, run: int, attempt: int) -> tuple[str, ...]:
    """The jobs that failed in one attempt of a run, which never change; none when it failed before any job started."""
    assert run > 0 and attempt > 0, f"run {run} attempt {attempt} are not positive numbers"
    viewed = answer_of(["gh", "run", "view", str(run), "--repo", repository, "--attempt", str(attempt), "--json", "jobs"])
    assert isinstance(viewed, dict), f"gh run view gave {type(viewed).__name__}, not an object"
    return tuple(job["name"] for job in viewed["jobs"] if job["conclusion"] in FAILED)


def report_of(upstream: Upstream) -> str:
    """The lines saying what the latest completed run of each workflow says: each failing job, then the summary."""
    runs = latest_runs(upstream)
    if any(run.failed for run in runs):
        active = active_workflows(upstream)
        runs = [run for run in runs if run.workflow_id in active]
    failing = [run for run in runs if run.failed]
    lines = [f"CI failure {run.commit[:COMMIT_DIGITS]} {run.workflow} / {job} {run.url}"
             for run in failing for job in failing_jobs(upstream.repository, run.id, run.attempt) or ("no job started",)]
    names = ", ".join(run.workflow for run in failing or runs)
    lines.append(f"CI {'failed' if failing else 'passed'} on {upstream.branch}: {names}" if runs else f"no completed CI runs on {upstream.branch}")
    assert len(lines) > len(failing), f"{len(failing)} failing runs gave only the lines {lines}; name a job for each"
    assert all("\n" not in line for line in lines), f"lines {lines} hold a line break"
    return "\n".join(lines)


def reading_of(upstream: Upstream) -> str:
    """What report_of gives, or the line saying why the runs could not be read."""
    assert upstream.repository and upstream.branch, f"{upstream} names no branch to read"
    try:
        text = report_of(upstream)
    except Unavailable as problem:
        text = f"CI unavailable: {problem}"
    except (KeyError, TypeError) as problem:
        text = f"CI unavailable: gh gave runs in a shape this release cannot read ({type(problem).__name__}: {problem}); update overwatch"
    assert text.strip(), f"reading {upstream} gave no text"
    return text


def cache_path(upstream: Upstream) -> Path:
    """Where the last reading of upstream is kept, so a restarted checker answers at once without asking again."""
    digest = hashlib.sha256(f"{upstream.repository}\0{upstream.branch}".encode()).hexdigest()[:20]
    path = Path(data_root(os.environ.get("OVERWATCH_DATA"))) / f"ci-{digest}.cache"
    assert path.is_absolute(), f"cache {path} is relative; keep it in the data directory"
    assert path.suffix != ".json", f"cache {path} looks like a session's state; give it another suffix"
    return path


def cached(upstream: Upstream, interval: float) -> tuple[str, float] | None:
    """The reading kept for upstream and its age in seconds; None when there is none younger than interval. Its age
    is told by the machine's monotonic clock, which every process shares; one kept before a restart reads as too new
    or too old, and is taken again."""
    assert interval > 0, f"interval {interval} must be positive"
    try:
        kept = json.loads(cache_path(upstream).read_text())
        text, age = kept["text"], time.monotonic() - kept["at"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(text, str) or not 0 <= age < interval:
        return None
    assert age >= 0, f"the reading of {upstream} is {-age}s in the future"
    return text, age


def keep(upstream: Upstream, text: str) -> None:
    """Replaces the reading kept for upstream in one step, so another checker never reads half of it."""
    assert text, f"nothing to keep for {upstream}"
    path = cache_path(upstream)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=f"{path.stem}.", suffix=".tmp", delete=False) as handle:
        handle.write(json.dumps({"at": time.monotonic(), "text": text}))
    Path(handle.name).replace(path)
    assert not Path(handle.name).exists(), f"{handle.name} was left behind"


def current(interval: float) -> tuple[str, float]:
    """What to print now, and the seconds until it is worth asking again."""
    assert interval > 0, f"interval {interval} must be positive"
    upstream = upstream_of()
    if upstream is None:
        return "no GitHub branch to follow", interval
    kept = cached(upstream, interval)
    if kept is not None:
        return kept[0], interval - kept[1]
    text = reading_of(upstream)
    keep(upstream, text)
    assert "\0" not in text, f"the reading of {upstream} holds a NUL character"
    return text, interval


def interval_of(given: str) -> float:
    """The seconds between readings that OVERWATCH_CI_INTERVAL gives; the default when it is not a positive number."""
    try:
        seconds = float(given)
    except ValueError:
        seconds = 0.0
    interval = seconds if 0 < seconds < float("inf") else INTERVAL_SECONDS
    assert interval > 0, f"{given!r} gave the interval {interval}"
    assert interval in (seconds, INTERVAL_SECONDS), f"{given!r} gave {interval}, neither its value nor the default"
    return interval


def main() -> None:
    """Prints each new reading until the process that started this one is gone."""
    interval = interval_of(os.environ.get("OVERWATCH_CI_INTERVAL", ""))
    parent = os.getppid()
    shown = ""
    assert interval > 0 and parent > 0, f"started by {parent} with interval {interval}"
    while os.getppid() == parent:
        text, wait = current(interval)
        assert text, "a reading always says something"
        if text != shown:
            print(text, flush=True)
            shown = text
        time.sleep(wait)


if __name__ == "__main__":
    main()

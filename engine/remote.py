"""What a session makes of runs that happen elsewhere, on commits already sent to a remote: which failures it has been
told of, which are on commits it made and so guard its completion, and the text that tells the agent.

These failures belong to a commit, not to the files as they are now, so they never enter the session's baseline and an
edit neither causes nor clears one. A checker with a `remote` in watchers.json reports them, each failure named by the
commit it is on, what failed, and the address of the run.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from discovery import REMOTE_CHECKERS
from records import Remote, Report, State
from workspace import authorship, commits_made


@dataclass(frozen=True)
class News:
    """What one read of the reports adds to a hook's output: the texts for the agent, whether they may wake an idle
    one, and the reports whose failures they tell of."""
    parts: tuple[str, ...]
    waking: bool
    failing: list[Report]


def is_remote(report: Report) -> bool:
    """Whether report tells of runs elsewhere rather than of the files here."""
    remote = report.name in REMOTE_CHECKERS
    assert report.name, "a report with no name came from no checker"
    assert not remote or report.dir is None, f"{report.name} reports on the repository, not on {report.dir}"
    return remote


def local_reports(reports: Iterable[Report]) -> list[Report]:
    """The reports on the files here, which alone have a baseline."""
    given = list(reports)
    local = [report for report in given if not is_remote(report)]
    assert len(local) <= len(given), f"{len(given)} reports gave {len(local)} local ones"
    assert not any(is_remote(report) for report in local), f"{[report.name for report in local]} include a remote one"
    return local


def remote_failures(reports: Iterable[Report]) -> tuple[str, ...]:
    """Every failure the remote reports name, leaving out a report that could not be read."""
    given = [report for report in reports if is_remote(report)]
    failures = tuple(name for report in given if report.failed and not report.environment for name in report.failures)
    assert len(failures) <= sum(len(report.failures) for report in given), f"{failures} came from no report"
    assert all(failures), f"failures {failures} include a blank one"
    return failures


def parts_of(failure: str) -> tuple[str, str, str]:
    """The commit a remote failure is on, what failed there, and the run's address."""
    commit, _, rest = failure.partition(" ")
    what, _, address = rest.rpartition(" ")
    assert commit, f"remote failure {failure!r} names no commit; start it with one"
    assert " " not in address, f"remote failure {failure!r} gave the address {address!r}; end it with one word"
    return commit, what, address


def remote_after(old: State, current: State, cwd: Path, edited: bool) -> Remote:
    """What the session knows of runs elsewhere after a read took it from old to current; edited when the read follows
    its own work, so the commits made since old are its own. A failure on one of its commits guards until the workflow
    passes or the session, having been told of it, commits again: nothing here can show that a fix works before it is
    sent to the remote, so holding on for that would leave the agent no way to finish."""
    assert cwd.is_absolute(), f"remote_after was given {cwd}; pass the repository's absolute path"
    known, failures = old.remote, remote_failures(current.reports)
    is_moved = edited and old.head is not None and current.head is not None and old.head != current.head
    made = commits_made(cwd, old.head, current.head) if is_moved else ()
    commits = tuple(dict.fromkeys((*known.commits, *made)))
    answered = tuple(dict.fromkeys((*known.answered, *(name for name in known.guarding if made and name in known.told))))
    unanswered = [name for name in failures if commits and name not in answered]
    guarding = tuple(name for name in unanswered if authorship(cwd, parts_of(name)[0]) in commits)
    assert set(guarding) <= set(failures), f"{guarding} guard but are not among the failures {failures}"
    return Remote(commits, tuple(dict.fromkeys((*known.told, *failures))), answered, guarding)


def untold(old: State, current: State) -> State:
    """current, remembering only what the agent had been told by old, for an event whose output tells it nothing."""
    kept = replace(current, told=old.told, remote=replace(current.remote, told=old.remote.told),
                   ratchet=replace(current.ratchet, told=old.ratchet.told))
    assert kept.reports == current.reports, "forgetting what was told changed the reports; replace only told"
    assert kept.remote.guarding == current.remote.guarding, f"forgetting what was told released {current.remote.guarding}"
    return kept


def listed(failures: Iterable[str]) -> str:
    """Each failure on a line of its own, for the agent."""
    parts = [parts_of(name) for name in failures]
    text = "\n".join(f"- {what} on {commit}: {address}" for commit, what, address in parts)
    assert text.count("\n") == max(len(parts) - 1, 0), f"{len(parts)} failures gave the list {text!r}"
    assert all(address in text for _, _, address in parts), f"the list {text!r} lost a run's address"
    return text


def remote_message(fresh: Iterable[str], guarding: tuple[str, ...]) -> str:
    """Tells the agent of the remote failures it has not heard of, apart for those on the session's own commits."""
    names = list(fresh)
    own = [name for name in names if name in guarding]
    others = [name for name in names if name not in guarding]
    parts = []
    if own:
        parts.append(f"overwatch: CI failed on a commit this session made:\n{listed(own)}\n"
                     "Read the run's log and fix the cause before finishing. Completion is guarded until the workflow passes "
                     "or you commit a fix; a rerun is enough when the failure is not in the code.")
    if others:
        parts.append(f"overwatch: CI is failing on the upstream branch, on commits this session did not make:\n{listed(others)}\n"
                     "This does not guard completion. Tell the user, and leave the fix to them unless it is part of the task.")
    assert bool(parts) == bool(names), f"{len(names)} failures gave {len(parts)} messages"
    assert len(own) + len(others) == len(names), f"{names} were split into {own} and {others}"
    return "\n\n".join(parts)


def remote_recovery(old: Iterable[Report], current: Iterable[Report]) -> str:
    """Tells the agent that a remote check which failed at the last read passes; nothing when none does."""
    failing = {report.name for report in old if is_remote(report) and report.failed and not report.environment}
    passing = [report for report in current if is_remote(report) and not report.failed and report.name in failing]
    text = "\n".join(f"overwatch: {report.summary}, after failing before." for report in passing)
    assert bool(text) == bool(passing), f"{len(passing)} recoveries gave the text {text!r}"
    assert len(passing) <= len(failing), f"{[report.name for report in passing]} recovered without failing first"
    return text


def remote_news(old: State, current: State) -> News:
    """What the agent has not heard of the remote reports: each failure once, and a recovery. A failure on the
    session's own commit is the agent's to fix whenever its run ends, so it may wake an idle one."""
    fresh = [name for name in remote_failures(current.reports) if name not in old.remote.told]
    texts = (remote_message(fresh, current.remote.guarding), remote_recovery(old.reports, current.reports))
    news = News(tuple(text for text in texts if text), any(name in current.remote.guarding for name in fresh),
                [report for report in current.reports if set(report.failures) & set(fresh)])
    assert bool(news.failing) == bool(fresh), f"{fresh} came from the reports {news.failing}"
    assert not news.waking or news.parts, "news that wakes the agent says nothing"
    return news

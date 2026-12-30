"""The triage inventory of a session: the failures its checks had before it changed anything and still report, kept in a
file that triage.py reads, so the agent is given one line and not thousands of old failures.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
from dataclasses import asdict

from messages import report_key
from records import TIMED_OUT, First, Report, Session, State, digest_of
from remote import local_reports
from sessions import log_path, write_log


def inherited_failures(old: State, current: State) -> list[Report]:
    """The reports of checks that failed on their first run in this session, for reasons in the code."""
    added = [report for report in current.reports if report_key(report) not in old.baseline]
    failing = [report for report in added if report.failed and not report.environment
               and (first := current.baseline.get(report_key(report))) is not None and first.failed]
    assert all(report in current.reports for report in failing), f"inherited failures {[report.name for report in failing]} are not this run's; select them from current.reports"
    assert not any(report_key(report) in old.baseline for report in failing), f"{[report.name for report in failing]} already had a baseline; leave out checks old.baseline holds"
    return failing


def is_silent(report: Report, first: First) -> bool:
    """Whether report says nothing of the failures first, its check's failing baseline, held: it could not finish, or it
    failed without naming any when the baseline named some."""
    assert first.failed, f"{report.name}'s baseline {first} passed; only a failing one has failures to inherit"
    is_unnamed = report.failed and not report.failures and bool(first.failures)
    silent = bool(report.environment) or TIMED_OUT in report.failures or is_unnamed
    assert silent or not report.environment, f"{report.name} could not run ({report.environment}) but was taken to say what fails"
    return silent


def still_inherited(report: Report, first: First) -> tuple[str, ...]:
    """The failures first, the check's failing baseline, named that its latest report does not show fixed: all of them
    when the check could not finish, as it then says nothing of them, or failed without naming any."""
    assert first.failed, f"{report.name}'s baseline {first} passed; only a failing one has failures to inherit"
    reported = frozenset(first.failures if is_silent(report, first) else report.failures)
    kept = tuple(name for name in first.failures if name in reported)
    assert set(kept) <= set(first.failures), f"{report.name} inherited {kept}, not among its baseline's failures"
    return kept


def inventory_entries(current: State, session: Session) -> list[dict[str, object]]:
    """Each check that still has inherited failures, as the triage inventory lists it: its latest report with only
    those failures, and the full log of its baseline in place of its output. A check whose baseline named no failure
    is listed for as long as it fails."""
    entries: list[dict[str, object]] = []
    for report in local_reports(current.reports):
        first = current.baseline.get(report_key(report))
        if first is None or not first.failed:
            continue
        failures = still_inherited(report, first)
        if not failures and (first.failures or not (report.failed or report.environment)):
            continue
        entry = {name: value for name, value in asdict(report).items() if name != "text"}
        entries.append({**entry, "failures": failures, "log": str(log_path(session, report, "baseline-"))})
    assert len(entries) <= len(current.baseline), f"{len(entries)} checks are listed from {len(current.baseline)} baselines; list each once"
    assert all("text" not in entry for entry in entries), f"entries with the fields {[*map(sorted, entries)]} keep a report's output; link its log instead"
    return entries


def save_inventory(session: Session, checks: list[dict[str, object]]) -> None:
    """Writes checks as session.inventory when it does not list just those already. A session that inherited nothing
    gets no file."""
    text = json.dumps({"digest": digest_of(checks), "checks": checks}, indent=2)
    saved = session.inventory.read_text() if session.inventory.exists() else None
    assert text.startswith("{"), f"the inventory of {len(checks)} checks is {text[:40]!r}, not a JSON object"
    if text != saved and (checks or saved is not None):
        session.inventory.write_text(text)
    assert session.inventory.exists() or not checks, f"{session.inventory} was not written for {len(checks)} checks"


def baseline_inventory(old: State, current: State, session: Session) -> str:
    """Keeps the inherited backlog inspectable without putting it in model context: writes session.inventory, what
    each check inherited and its latest report has not shown fixed, whenever that changes, and returns the notice of
    the checks that first failed in this run. The baseline itself stays as it was, so a failure that comes back is
    listed again, and is still no regression."""
    added = inherited_failures(old, current)
    assert session.inventory.parent == session.state.parent, f"the inventory {session.inventory} is not beside its state {session.state}"
    for report in added:
        write_log(session, report, "baseline-")
    checks = inventory_entries(current, session)
    save_inventory(session, checks)
    assert len(checks) >= len(added), f"{session.inventory} lists {len(checks)} checks, not the {len(added)} that first failed now"
    if not added:
        return ""
    count = sum(len(report.failures) for report in added)
    detail = f"{count} named issues" if count else "individual issue names unavailable; see full logs"
    policy = ("Inherited findings guard completion and protected actions. "
              if current.inherited == "block"
              else "It is not a Stop blocker; only new failures are guarded. ")
    return (f"overwatch: inherited backlog in {len(added)} checks ({detail}). "
            f"{policy}"
            f"Triage inventory: `{session.inventory}`. Filter or page it with engine/triage.py; full logs are linked there.")

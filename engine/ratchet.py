"""The soft ratchet on a session's inherited failures, as spec/Ratchet.tla models it: those still to fix only ever become
fewer, and the agent is told once of each that was fixed and came back. That never holds completion, since a fix that
makes something else worse is rightly reverted.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

from inventory import is_silent
from messages import failing_line, report_key, where
from records import First, Ratchet, Report, State
from remote import local_reports

# What stands for the failure of a check that names none: that it fails at all.
UNNAMED = "failing"


def held_by(report: Report | First, key: str) -> dict[str, str]:
    """The failures a result of the check at key holds, by the name the ratchet saves each under."""
    names = report.failures or (UNNAMED,) if report.failed else ()
    held = {f"{key}\0{name}": name for name in names}
    assert bool(held) == report.failed, f"a result of {key!r} that failed {report.failed} holds {names}"
    assert all(saved.startswith(key) for saved in held), f"{list(held)} are not saved under {key!r}"
    return held


def inherited_results(state: State) -> list[tuple[Report, First]]:
    """Each check with inherited failures whose latest report says which of them it still holds, with its baseline."""
    results = [(report, first) for report in local_reports(state.reports)
               if (first := state.baseline.get(report_key(report))) is not None and first.failed and not is_silent(report, first)]
    assert len(results) <= len(state.reports), f"{len(results)} results came from {len(state.reports)} reports"
    assert all(first.failed for _, first in results), f"{[(report.name, first.summary) for report, first in results if not first.failed]} passed at first, so inherited nothing"
    return results


def ratchet_after(old: State, current: State) -> Ratchet:
    """The ratchet once current's reports are read: the model's Read, heard."""
    fixed, told = dict.fromkeys(old.ratchet.fixed), dict.fromkeys(old.ratchet.told)
    for report, first in inherited_results(current):
        key = report_key(report)
        held = held_by(report, key)
        told.update(dict.fromkeys(name for name in held if name in fixed))
        fixed.update(dict.fromkeys(name for name in held_by(first, key) if name not in held))
    ratchet = Ratchet(tuple(fixed), tuple(told))
    assert ratchet.fixed[:len(old.ratchet.fixed)] == old.ratchet.fixed, f"the ratchet let go of a failure it held fixed: {old.ratchet.fixed}"
    assert set(ratchet.told) <= set(ratchet.fixed), f"{ratchet.told} came back without having been fixed"
    return ratchet


def returned_message(old: State, current: State) -> str:
    """Tells the agent which inherited failures were fixed and are back, each once; empty when there are none."""
    before, told = set(old.ratchet.told), set(current.ratchet.told)
    assert before <= told, f"the ratchet forgot that the agent was told of {before - told}"
    policy = ("Inherited failures hold completion in this project. " if current.inherited == "block"
              else "This does not hold completion. ")
    messages: list[str] = []
    for report, _ in inherited_results(current):
        back = [name for saved, name in held_by(report, report_key(report)).items() if saved in told and saved not in before]
        if back:
            messages.append(
                f"overwatch: `{report.command}`{where(report)} has inherited failures that were fixed and are back: {report.summary}\n"
                f"{failing_line([name for name in back if name != UNNAMED])}"
                f"{policy}If a fix was reverted on purpose, carry on; otherwise restore it.")
    assert bool(messages) == (before != told), f"{len(messages)} messages tell of {sorted(told - before)}"
    return "\n\n".join(messages)

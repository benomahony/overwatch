"""The soft ratchet on inherited failures: one that was fixed and comes back is told once, and never holds completion.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import unittest
from dataclasses import replace

import paths
import engine
import ratchet
import records
from codex_hook import fixture_report

assert paths.ROOT.is_dir(), "tests run from a checkout"

PASSED = fixture_report()


def failing(names: list[str]) -> records.Report:
    """The fixture check failing with names, or failing without naming any when there are none."""
    report = fixture_report(failed=True, failures=tuple(names), summary=f"{len(names)} failed")
    assert report.failed, f"the report of {names} passed"
    assert list(report.failures) == names, f"fixture_report named {report.failures} when given {names}; it must keep each name in order"
    return report


def state_after(old: records.State, report: records.Report) -> records.State:
    """The state after a session in old reads report, as checked_state leaves it."""
    current = engine.report_state([report], old)
    current = replace(current, ratchet=ratchet.ratchet_after(old, current))
    lost = set(old.ratchet.fixed) - set(current.ratchet.fixed)
    assert current.reports == (report,), f"the state holds {current.reports}, not {report}"
    assert not lost, f"reading {report} forgot that {lost} were fixed"
    return current


class RatchetTests(unittest.TestCase):
    def test_a_failure_that_was_fixed_and_comes_back_is_told_once_and_guards_nothing(self) -> None:
        both = failing(["a", "b"])
        start = state_after(engine.State(), both)
        fixed = state_after(start, failing(["b"]))
        back = state_after(fixed, both)
        self.assertEqual(ratchet.returned_message(start, fixed), "")
        told = ratchet.returned_message(fixed, back)
        self.assertIn("Failing: `a`.", told)
        self.assertIn("This does not hold completion.", told)
        self.assertEqual(engine.gate_reports(back), [])
        self.assertEqual(ratchet.returned_message(back, state_after(back, both)), "")
        refixed = state_after(back, failing(["b"]))
        self.assertEqual(ratchet.returned_message(refixed, state_after(refixed, both)), "")

    def test_a_check_that_names_no_failures_comes_back_as_a_whole(self) -> None:
        fixed = state_after(state_after(engine.State(), failing([])), PASSED)
        told = ratchet.returned_message(fixed, state_after(fixed, failing([])))
        self.assertIn("were fixed and are back", told)
        self.assertNotIn("Failing:", told)

    def test_a_report_that_says_nothing_neither_fixes_nor_brings_back(self) -> None:
        start = state_after(engine.State(), failing(["a", "b"]))
        for silent in (failing([records.TIMED_OUT]), replace(PASSED, environment="no such tool"), failing([])):
            with self.subTest(silent=silent):
                self.assertEqual(state_after(start, silent).ratchet, records.Ratchet())

    def test_a_return_the_agent_did_not_hear_of_is_told_at_the_next_read(self) -> None:
        fixed = state_after(state_after(engine.State(), failing(["a"])), PASSED)
        unheard = engine.untold(fixed, state_after(fixed, failing(["a"])))
        self.assertIn("`a`", ratchet.returned_message(unheard, state_after(unheard, failing(["a"]))))

    def test_a_new_failure_is_not_told_as_one_that_came_back(self) -> None:
        fixed = state_after(state_after(engine.State(), failing(["a", "b"])), failing(["b"]))
        broken = state_after(fixed, failing(["b", "new"]))
        self.assertEqual(ratchet.returned_message(fixed, broken), "")
        self.assertEqual([report.name for report in engine.gate_reports(broken)], ["fixture"])

    def test_the_message_says_when_the_project_holds_completion_on_inherited_failures(self) -> None:
        fixed = state_after(state_after(engine.State(inherited="block"), failing(["a"])), PASSED)
        told = ratchet.returned_message(fixed, state_after(fixed, failing(["a"])))
        self.assertIn("Inherited failures hold completion in this project.", told)
        self.assertNotIn("does not hold", told)

    def test_the_ratchet_is_saved_with_the_session(self) -> None:
        fixed = state_after(state_after(engine.State(), failing(["a", "b"])), failing(["b"]))
        back = state_after(fixed, failing(["a", "b"]))
        self.assertTrue(back.ratchet.told)
        self.assertEqual(records.state_from(json.loads(json.dumps(records.state_json(back)))), back)


if __name__ == "__main__":
    unittest.main()

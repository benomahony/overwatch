"""Protect the link between executable behavior and published documentation."""
import contextlib
import io
from pathlib import Path
import re
import sys
import tempfile
import unittest

from acceptance.catalog import SCENARIOS
from acceptance.dsl import Scenario
from acceptance.runner import scenario_suite
from acceptance import vocabulary
import paths
import scenarios

assert str(paths.ROOT / "scripts") in sys.path, f"{paths.ROOT / 'scripts'} is not on sys.path {sys.path}; paths puts scripts/ there so scenarios imports by name"


def sample_scenario() -> Scenario:
    """A minimal implemented scenario whose three steps do nothing, for tests about the catalog machinery itself."""
    scenario = (Scenario("Sample behavior", "Writing", "Documentation")
                .given("A fixture is ready", codex=lambda world: None)
                .when("The operation runs", codex=lambda world: None)
                .then("The expected result holds", codex=lambda world: None))
    keywords = [step.keyword for step in scenario.steps]
    assert keywords == ["Given", "When", "Then"], f"sample scenario has steps {keywords}; keep one Given, When and Then"
    assert scenario.status == "implemented", f"sample scenario is {scenario.status!r}; tests rely on it running"
    return scenario


class ScenarioContractTests(unittest.TestCase):
    def setUp(self) -> None:
        """Gives each test its own behavior document in a fresh temporary directory, removed after the test."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.document = scenarios.BehaviorDocument(Path(temporary.name))
        assert self.document.target.parent == Path(temporary.name).resolve(), f"behavior document at {self.document.target} escaped {temporary.name}"
        assert self.document.read() == "", f"fresh behavior document already holds {self.document.read()!r}; tests need it empty"

    def test_implemented_steps_require_executable_bindings(self) -> None:
        scenario = Scenario("Unbound behavior", "Writing", "Documentation").given("Setup").when("Action").then("Outcome")
        with self.assertRaisesRegex(ValueError, "executable action"):
            scenario.validate()

    def test_assertions_cannot_precede_the_action(self) -> None:
        scenario = Scenario("Out of order", "Writing", "Documentation", status="proposed").given("Setup").then("Outcome").when("Action")
        with self.assertRaisesRegex(ValueError, "out of order"):
            scenario.validate()

    def test_failed_steps_abort_the_remaining_scenario(self) -> None:
        visited = []
        scenario = (Scenario("Failing action", "Writing", "Documentation")
                    .given("Setup is complete", codex=lambda world: visited.append("setup"))
                    .when("The action fails", codex=lambda world: self.assertEqual(visited, []))
                    .then("This must not execute", codex=lambda world: visited.append("assertion")))
        with self.assertRaisesRegex(AssertionError, "When The action fails"):
            scenario.execute(None, "codex")
        self.assertEqual(visited, ["setup"])

    def test_proposals_are_not_tests_or_verified_documentation(self) -> None:
        proposal = Scenario("Future behavior", "Writing", "Planned", status="proposed").given("Setup").when("Action").then("Outcome")
        self.assertEqual(scenario_suite((proposal,)).countTestCases(), 0)
        rendered = scenarios.render_scenarios((sample_scenario(), proposal))
        verified, proposed = rendered.split("#### Future behavior")
        self.assertIn("Tags: codex.", verified)
        self.assertNotIn("View test", proposed)
        with self.assertRaisesRegex(ValueError, "cannot be executed"):
            proposal.execute(None, "codex")

    def test_duplicate_titles_cannot_hide_a_scenario(self) -> None:
        with self.assertRaisesRegex(ValueError, "unique"):
            scenario_suite((sample_scenario(), sample_scenario()))

    def test_failing_scenarios_do_not_overwrite_published_docs(self) -> None:
        scenario = (Scenario("Broken behavior", "Writing", "Documentation")
                    .given("Setup is complete", codex=lambda world: world.fail("deliberate failure"))
                    .when("The action runs", codex=lambda world: None)
                    .then("An outcome is checked", codex=lambda world: None))
        self.document.write("previously verified documentation\n")
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(scenarios.PublishError, "scenarios failed"):
                scenarios.publish_scenarios((scenario,), document=self.document)
        self.assertEqual(self.document.read(), "previously verified documentation\n")

    def test_check_mode_rejects_stale_docs_without_rewriting_them(self) -> None:
        scenario = sample_scenario()
        self.document.write("stale documentation\n")
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(scenarios.PublishError, "out of date"):
                scenarios.publish_scenarios((scenario,), check=True, document=self.document)
            self.assertEqual(self.document.read(), "stale documentation\n")
            scenarios.publish_scenarios((scenario,), document=self.document)
            scenarios.publish_scenarios((scenario,), check=True, document=self.document)
        self.assertEqual(self.document.read(), scenarios.render_scenarios((scenario,)))

    def test_scenarios_run_on_each_integration_that_carries_out_every_step(self) -> None:
        both = (Scenario("Shared behavior", "Writing", "Documentation")
                .given("Setup", codex=lambda world: None, claude=lambda world: None)
                .when("Action", codex=lambda world: None, claude=lambda world: None)
                .then("Outcome", codex=lambda world: None, claude=lambda world: None))
        self.assertEqual(both.integrations, ("claude", "codex"))
        self.assertEqual(scenario_suite((both,)).countTestCases(), 2)
        partial = (Scenario("Partial behavior", "Writing", "Documentation")
                   .given("Setup", codex=lambda world: None, claude=lambda world: None)
                   .when("Action", codex=lambda world: None)
                   .then("Outcome", codex=lambda world: None))
        with self.assertRaisesRegex(ValueError, "only some steps"):
            partial.validate()
        with self.assertRaisesRegex(ValueError, "has no steps for claude"):
            sample_scenario().execute(None, "claude")

    def test_the_behaviour_form_must_offer_every_catalog_capability_and_feature(self) -> None:
        dropdown = "  - type: dropdown\n    id: {}\n    attributes:\n      options:\n        - {}\n        - {}\n    validations:\n"
        form = dropdown.format("capability", "{0}", scenarios.NEW_CAPABILITY) + dropdown.format("feature", "{1}", scenarios.NEW_FEATURE)
        scenarios.check_form((sample_scenario(),), form.format("Writing", "Documentation"))
        with self.assertRaisesRegex(scenarios.PublishError, "feature dropdown"):
            scenarios.check_form((sample_scenario(),), form.format("Writing", "Docs"))
        with self.assertRaisesRegex(scenarios.PublishError, "capability dropdown"):
            scenarios.check_form((sample_scenario(),), form.format("Write", "Documentation"))


def spec_names() -> set[str]:
    """Every variable and definition the modules in spec/ declare."""
    text = "\n".join(path.read_text() for path in sorted((paths.ROOT / "spec").glob("*.tla")))
    definitions = set(re.findall(r"^(\w+)(?:\([^)]*\))? ==", text, re.M))
    variables = {name for block in re.findall(r"^VARIABLES\s+(.*?)\n\s*\n", text, re.M | re.S) for name in re.findall(r"\w+", block)}
    assert {"Guard", "Request"} <= definitions and {"corrections", "head"} <= variables, f"spec/ parsed to {len(definitions)} definitions and {len(variables)} variables; check the patterns"
    return definitions | variables


class VocabularyTests(unittest.TestCase):
    def test_implemented_steps_speak_the_vocabulary(self) -> None:
        used: dict[str, set[str]] = {"state": set(), "action": set()}
        for scenario in (scenario for scenario in SCENARIOS if scenario.status == "implemented"):
            for kind, text in scenarios.phases(scenario):
                facts = vocabulary.state_facts(text) if kind == "state" else vocabulary.action_facts(text)
                known = vocabulary.STATES if kind == "state" else vocabulary.ACTIONS
                with self.subTest(scenario=scenario.title, step=text):
                    self.assertEqual([fact for fact in facts if fact not in known], [])
                used[kind].update(facts)
        self.assertEqual(set(vocabulary.STATES) - used["state"], set(), "vocabulary states no implemented step uses")
        self.assertEqual(set(vocabulary.ACTIONS) - used["action"], set(), "vocabulary actions no implemented step takes")

    def test_the_vocabulary_names_only_what_the_specification_declares(self) -> None:
        declared = spec_names()
        for phrase, names in (vocabulary.STATES | vocabulary.ACTIONS).items():
            with self.subTest(phrase=phrase):
                self.assertEqual([name for name in names if name not in declared], [])


if __name__ == "__main__":
    unittest.main()

"""Verify the executable acceptance scenarios, then generate or check their docs."""
from __future__ import annotations

import argparse
import importlib
import inspect
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://github.com/benomahony/overwatch/blob/main"
FORM = ROOT / ".github" / "ISSUE_TEMPLATE" / "behaviour.yml"
NEW_FEATURE = "A new feature"
NEW_CAPABILITY = "A new capability"
sys.path.insert(0, str(ROOT / "tests"))

catalog = importlib.import_module("acceptance.catalog")
dsl = importlib.import_module("acceptance.dsl")
runner = importlib.import_module("acceptance.runner")
vocabulary = importlib.import_module("acceptance.vocabulary")

class PublishError(Exception):
    """The guide was not published: its scenarios failed, or in check mode it is out of date. Says what to run."""


class BehaviorDocument:
    """The behavior guide, behavior.md, at one path inside the directory it is given, fixed when it is created."""
    NAME = "behavior.md"

    def __init__(self, directory: Path) -> None:
        """Resolves the guide's path once, so every later read and write acts on the same file checked here."""
        self.directory = directory.resolve()
        expected = self.directory / self.NAME
        self.target = expected.resolve()
        if self.target != expected:
            raise ValueError(f"{expected} resolves to {self.target}; remove the link so the guide stays in {self.directory}")
        assert self.directory.is_absolute(), f"guide directory {self.directory} is relative after resolve(); resolve it before joining"
        assert self.target.parent == self.directory, f"{self.target} is not directly inside {self.directory}; resolve the directory first"

    def read(self) -> str:
        """Returns the guide's text, or an empty string when it has not been generated yet."""
        assert self.target.parent == self.directory, f"guide target {self.target} moved out of {self.directory}; create a new BehaviorDocument"
        try:
            text = self.target.read_text()
        except FileNotFoundError:
            text = ""
        assert self.target.name == self.NAME, f"guide target {self.target} is not {self.NAME}; create a new BehaviorDocument"
        return text

    def write(self, text: str) -> None:
        """Replaces the guide at the target fixed in __init__ with text, then confirms the file holds exactly that."""
        assert text.endswith("\n"), f"guide text ends with {text[-20:]!r}; render_scenarios always ends it with a newline"
        self.target.write_text(text)
        assert self.target.read_text() == text, f"{self.target} does not hold what was just written; check the disk and rerun"


def source_link(path: Path, line: int) -> str:
    """Links to line of path, a file in this repository, on GitHub's main branch."""
    assert line >= 1, f"line {line} of {path} is not a line number; inspect counts from 1"
    link = f"{SOURCE}/{path.resolve().relative_to(ROOT).as_posix()}#L{line}"
    assert link.startswith(f"{SOURCE}/") and ".." not in link, f"{link} points outside the repository; pass a path under {ROOT}"
    return link


def scenario_link(scenario: dsl.Scenario) -> str | None:
    """Links to the line in the catalog that defines scenario, or None when its title is not written there literally."""
    source = ROOT / "tests" / "acceptance" / "catalog.py"
    lines = source.read_text().splitlines()
    line = next((number for number, text in enumerate(lines, 1) if f'Scenario("{scenario.title}"' in text), None)
    assert line is None or 1 <= line <= len(lines), f"{scenario.title!r} found at line {line} of {len(lines)}; count lines from 1"
    link = None if line is None else source_link(source, line)
    assert link is None or link.endswith(f"catalog.py#L{line}"), f"{scenario.title!r} links to {link}, not its line in {source.name}"
    return link


def action_link(action: object) -> str:
    """Links to the source of a step's action, unwrapping the partialmethod the steps are built from."""
    method = getattr(action, "__partialmethod__", getattr(action, "_partialmethod", None))
    method = method.func if method is not None else action
    source = inspect.getsourcefile(method)
    assert source is not None, f"{action!r} has no source file to link to; bind the step to a function written in tests/acceptance"
    link = source_link(Path(source), inspect.getsourcelines(method)[1])
    assert Path(source).name in link, f"{action!r} links to {link}, not its source {source}"
    return link


def step_text(step: dsl.Step) -> str:
    """The step's text, linked to the source of its action on one integration, or followed by a link per
    integration when several carry it out."""
    assert step.text.strip(), f"a {step.keyword} step has blank text; describe it in the catalog"
    if not step.actions:
        return step.text
    links = {name: action_link(action) for name, action in step.actions.items()}
    if len(links) == 1:
        text = f"[{step.text}]({next(iter(links.values()))})"
    else:
        text = f"{step.text} ({', '.join(f'[{dsl.INTEGRATIONS[name]}]({link})' for name, link in links.items())})"
    assert text.removeprefix("[").startswith(step.text), f"{step.keyword} step renders as {text!r}, which loses its text"
    return text


def render_scenarios(scenarios: tuple[dsl.Scenario, ...]) -> str:
    """Renders the behavior guide: scenarios grouped by capability, then by feature, each tagged with the
    integrations that carry it out."""
    assert scenarios, f"no scenarios to render ({len(scenarios)}); pass SCENARIOS from tests/acceptance/catalog.py"
    for scenario in scenarios:
        scenario.validate()
    lines = ["# How Overwatch behaves", "",
             "Generated from the executable scenarios in `tests/acceptance/catalog.py`.",
             "Run `python3 scripts/scenarios.py` to verify the scenarios and regenerate this page.",
             "Each capability groups the features that deliver it, and each scenario is tagged with the agents it is verified on.", ""]
    for capability in dict.fromkeys(scenario.capability for scenario in scenarios):
        lines.extend([f"## {capability}", ""])
        selected = [scenario for scenario in scenarios if scenario.capability == capability]
        for feature in dict.fromkeys(scenario.feature for scenario in selected):
            lines.extend([f"### {feature}", ""])
            for scenario in selected:
                if scenario.feature != feature:
                    continue
                lines.extend([f"#### {scenario.title}", "", f"Tags: {', '.join((*scenario.integrations, *scenario.tags))}."])
                link = scenario_link(scenario)
                if link:
                    lines.append(f"[{'View test' if scenario.status == 'implemented' else 'View proposal'}]({link})")
                lines.append("")
                lines.extend(f"- **{step.keyword}** {step_text(step)}." for step in scenario.steps)
                lines.append("")
    guide = "\n".join(lines).rstrip() + "\n"
    missing = [scenario.title for scenario in scenarios if f"#### {scenario.title}\n" not in guide]
    assert not missing, f"guide leaves out scenarios {missing}; check the capability and feature grouping above"
    return guide


def phases(scenario: dsl.Scenario) -> list[tuple[str, str]]:
    """The scenario's steps as alternating states and actions: each run of Given or Then steps, with the And steps
    that continue it, joined into one state, and each run of When steps into one action."""
    assert scenario.steps and scenario.steps[0].keyword == "Given", f"{scenario.title!r} has steps {scenario.steps}; start it from a Given state"
    kinds = {"Given": "state", "When": "action", "Then": "state"}
    runs: list[tuple[str, list[str]]] = []
    current, texts = "", []
    for step in scenario.steps:
        kind = kinds.get(step.keyword, current)
        if kind != current:
            current, texts = kind, []
            runs.append((kind, texts))
        texts.append(step.text)
    assert [kind for kind, _ in runs][::2] == ["state"] * len(runs[::2]), f"{scenario.title!r} does not alternate states and actions"
    return [(kind, " and ".join([texts[0], *(text[0].lower() + text[1:] for text in texts[1:])])) for kind, texts in runs]


def modelled(fact: str, vocabulary_of: dict[str, tuple[str, ...]]) -> str:
    """fact, followed by the spec names the vocabulary ties it to, or by "not modelled" when it ties it to none."""
    assert fact, f"a step states the empty fact {fact!r}; word each fact it joins"
    names = vocabulary_of.get(fact)
    label = fact if names is None else f"{fact} · <i>{', '.join(names) or 'not modelled'}</i>"
    assert label.startswith(fact), f"{fact!r} is labelled {label!r}, which does not begin with it"
    return label


def known_facts(facts: tuple[str, ...], text: str, vocabulary_of: dict[str, tuple[str, ...]]) -> tuple[str, ...]:
    """facts when the vocabulary knows every one of them, else text as a single fact, as a proposal's wording is."""
    assert facts and text, f"{text!r} states the facts {facts}; give a step's text and what it states"
    known = facts if all(fact in vocabulary_of for fact in facts) else (vocabulary.lowered(text),)
    assert known, f"{text!r} is drawn with no fact"
    return known


def state_of(text: str) -> tuple[str, ...]:
    """The facts a state's text states, in one order however it lists them, so the same facts are the same state."""
    assert text, f"a state is worded {text!r}; word what it states"
    facts = tuple(sorted(known_facts(vocabulary.state_facts(text), text, vocabulary.STATES)))
    assert facts, f"{text!r} states no facts"
    return facts


def graph_edges(scenario: dsl.Scenario) -> list[tuple[tuple[str, ...], tuple[str, ...], str, str]]:
    """Each action of the scenario, as the state before it, the state after it, its label and an integration that
    carries it out, or "proposed" when none does yet."""
    steps = phases(scenario)
    assert len(steps) > 2, f"{scenario.title!r} has phases {steps}; it needs a state, an action and a state"
    edges = []
    for (_, before), (_, action), (_, after) in zip(steps[::2], steps[1::2], steps[2::2]):
        taken = known_facts(vocabulary.action_facts(action), action, vocabulary.ACTIONS)
        label = "<br/>".join(modelled(step, vocabulary.ACTIONS) for step in taken)
        edges.extend((state_of(before), state_of(after), label, integration) for integration in scenario.integrations or ("proposed",))
    assert edges, f"{scenario.title!r} draws no action"
    return edges


def link_styles(integrations: list[str]) -> list[str]:
    """The Mermaid lines colouring each edge of a graph, given the integration each edge is drawn for, in order."""
    colours = {"claude": "#d97757", "codex": "#3b82f6", "proposed": "#9ca3af"}
    assert set(integrations) <= set(colours), f"edges are drawn for {set(integrations)}; give each a colour among {colours}"
    drawn: dict[str, list[str]] = {integration: [] for integration in colours}
    for index, integration in enumerate(integrations):
        drawn[integration].append(str(index))
    styles = [f"    linkStyle {','.join(indices)} stroke:{colours[integration]},stroke-width:2px" for integration, indices in drawn.items() if indices]
    assert len(styles) == len(set(integrations)), f"{len(styles)} styles colour the edges of {set(integrations)}"
    return styles


def graph_scenarios(scenarios: tuple[dsl.Scenario, ...]) -> str:
    """A Mermaid flowchart of the catalog: each state is a node holding the facts its steps state, so states with
    the same facts in any order share a node, and each action is an edge from the state before it to the state after
    it, drawn per integration that carries it out and dashed when it is only proposed. Facts and actions are labelled
    with the spec names tests/acceptance/vocabulary.py ties them to."""
    assert scenarios, f"no scenarios to graph ({len(scenarios)}); pass SCENARIOS from tests/acceptance/catalog.py"
    for scenario in scenarios:
        scenario.validate()
    drawn_edges = [edge for scenario in scenarios for edge in graph_edges(scenario)]
    states = dict.fromkeys(state for before, after, _, _ in drawn_edges for state in (before, after))
    nodes = {facts: f"s{number}" for number, facts in enumerate(states)}
    edges = [(nodes[before], nodes[after], label, integration) for before, after, label, integration in drawn_edges]
    quote = lambda text: '"' + text.replace('"', "#quot;") + '"'
    lines = ["flowchart LR", *(f"    {node}[{quote('<br/>'.join(modelled(fact, vocabulary.STATES) for fact in facts))}]" for facts, node in nodes.items())]
    lines.extend(f"    {source} {'-.->' if integration == 'proposed' else '-->'}|{quote(action)}| {target}" for source, target, action, integration in edges)
    lines.extend(link_styles([integration for _, _, _, integration in edges]))
    assert len(lines) > len(nodes), f"the graph has {len(nodes)} states and no edges; the catalog's scenarios need When steps"
    return "\n".join(lines) + "\n"


def publish_scenarios(scenarios: tuple[dsl.Scenario, ...], check: bool = False,
                      document: BehaviorDocument | None = None) -> None:
    """Runs the scenarios, then writes the guide, or with check compares it. Raises PublishError when either fails."""
    assert scenarios, f"no scenarios to publish ({len(scenarios)}); pass SCENARIOS from tests/acceptance/catalog.py"
    result = unittest.TextTestRunner(stream=sys.stderr).run(runner.scenario_suite(scenarios))
    document = document or BehaviorDocument(ROOT / "docs")
    if not result.wasSuccessful():
        raise PublishError(f"behavior scenarios failed, so {document.target} was left as it was; fix the failures above and rerun")
    rendered = render_scenarios(scenarios)
    if check:
        existing = document.read()
        if existing != rendered:
            raise PublishError(f"{document.target} is out of date; run python3 scripts/scenarios.py")
    else:
        document.write(rendered)
    assert document.read() == rendered, f"{document.target} differs from the rendered guide after a passing run; rerun python3 scripts/scenarios.py"


def form_options(form: str, field: str) -> list[str]:
    """The options of the field dropdown in the behaviour issue form's text, in the order the form lists them."""
    assert f"id: {field}" in form, f"the behaviour form has no dropdown with id: {field}; restore it in {FORM}"
    block = form.split(f"id: {field}", 1)[1].split("validations:", 1)[0]
    options = [line.strip().removeprefix("- ") for line in block.splitlines() if line.strip().startswith("- ")]
    assert options, f"the {field} dropdown in {FORM} lists no options; list the catalog's values"
    return options


def check_form(scenarios: tuple[dsl.Scenario, ...], form: str) -> None:
    """Raises PublishError unless the form's Capability and Feature dropdowns list every catalog capability and
    feature, sorted, then NEW_CAPABILITY or NEW_FEATURE."""
    assert scenarios, f"no scenarios to check the form against ({len(scenarios)}); pass SCENARIOS from tests/acceptance/catalog.py"
    for field, used, new in (("capability", {scenario.capability for scenario in scenarios}, NEW_CAPABILITY),
                             ("feature", {scenario.feature for scenario in scenarios}, NEW_FEATURE)):
        expected = [*sorted(used), new]
        offered = form_options(form, field)
        if offered != expected:
            raise PublishError(f"{FORM} offers {field} options {offered}, not the catalog's {expected}; make its {field} dropdown match")
        assert offered[-1] == new, f"the {field} dropdown ends with {offered[-1]!r}; keep {new!r} last"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Run the scenarios and reject stale docs without rewriting them")
    parser.add_argument("--graph", action="store_true", help="Print the catalog as a Mermaid graph of states and actions, without running it")
    args = parser.parse_args()
    assert catalog.SCENARIOS, "tests/acceptance/catalog.py defines no SCENARIOS; add at least one"
    if args.graph:
        print(graph_scenarios(catalog.SCENARIOS), end="")
        return 0
    try:
        publish_scenarios(catalog.SCENARIOS, args.check)
        check_form(catalog.SCENARIOS, FORM.read_text())
    except PublishError as error:
        print(error, file=sys.stderr)
        return 1
    assert BehaviorDocument(ROOT / "docs").read(), "docs/behavior.md is empty after publishing; rerun python3 scripts/scenarios.py"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

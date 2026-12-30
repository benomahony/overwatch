"""Guard decisions use the newest publication on a verified workspace."""
import sys

import paths
import asking
import daemon
import engine
from daemon_case import DaemonCase
from daemons import eventually


class FreshnessTests(DaemonCase):
    def answered(self, name: str, tool: str = "") -> dict:
        event = {"hook_event_name": name, "session_id": "fresh", "cwd": str(self.project), "tool_name": tool, "tool_input": {}}
        reply = daemon.ask(self.project, self.data, {"op": "event", "event": event})
        self.assertIn("output", reply)
        return reply["output"]

    def save_input(self, value: str) -> None:
        path = self.project / "input"
        path.write_text(value)
        self.assertEqual(path.read_text(), value)

    def standalone(self) -> None:
        source = """from pathlib import Path
path = Path("input")
value = path.read_text()
if value == "PENDING":
    path.write_text("FAIL")
    value = "PASS"
print("RESULT:", value)
"""
        self.override(argv=[], baseline=[sys.executable, "-c", source])
        self.save_input("PASS")
        self.serving(idle=15)
        self.assertEqual(self.answered("SessionStart"), {})

    def test_stop_retries_a_standalone_suite_overtaken_by_an_edit(self) -> None:
        self.standalone()
        self.save_input("PENDING")
        self.assertEqual(self.answered("Stop").get("decision"), "block")

    def test_publication_waits_when_no_standalone_result_is_current(self) -> None:
        source = """from pathlib import Path
with Path("input").open("a") as page:
    page.write("edit")
print("RESULT: PASS")
"""
        self.override(argv=[], baseline=[sys.executable, "-c", source],
                      gate={"protected_actions": [{"tool": "Publish"}]})
        self.serving(idle=15)
        refusal = self.answered("PreToolUse", "Publish")["hookSpecificOutput"]
        self.assertEqual(refusal["permissionDecision"], "deny")
        self.assertIn("changed during three checks", refusal["permissionDecisionReason"])
        self.assertIn("Changed during the last: input. If a check writes these itself, add them to .gitignore.", refusal["permissionDecisionReason"])
        self.assertEqual(self.answered("PreToolUse", "Read"), {})

    def test_stop_consumes_a_new_failure_without_an_edit(self) -> None:
        """A later publication guards Stop even if the follower delivers the previous pass afterwards."""
        source = f"""import time
from pathlib import Path
print("RESULT: PASS", flush=True)
while not Path({str(self.fixed)!r}).exists():
    if not Path({str(self.fixed.parent)!r}).exists():
        raise SystemExit
    time.sleep(.02)
print("RESULT: FAIL", flush=True)
time.sleep(30)
"""
        self.override(argv=[sys.executable, "-c", source], settle=.1)
        self.serving(idle=15)
        self.assertEqual(self.answered("SessionStart"), {})
        old = asking.latest(self.project, self.data, "settled")
        self.publish_failure()
        eventually(self.summaries, lambda lines: lines == ["RESULT: FAIL"])
        self.assertEqual(self.answered("Stop").get("decision"), "block")

        event = engine.Event("PostToolUse", "fresh", str(self.project), "", {})
        self.assertEqual(engine.followed_output(event, self.data, old, self.project), {})
        with engine.locked(engine.state_path(event, self.project, self.data), self.data) as session:
            latest = engine.load_state(session).reports[0]
        self.assertTrue(latest.failed)
        self.assertGreater(latest.generation, old[0].generation)

    def publish_failure(self) -> None:
        self.fixed.touch()
        self.assertTrue(self.fixed.exists())

    def test_delayed_follower_cannot_certify_an_unseen_edit(self) -> None:
        source = """import time
from pathlib import Path
print("RESULT:", Path("input").read_text(), flush=True)
time.sleep(30)
"""
        self.save_input("PASS")
        self.override(argv=[sys.executable, "-c", source], settle=.1)
        self.serving(idle=15)
        self.assertEqual(self.answered("SessionStart"), {})
        old = asking.latest(self.project, self.data, "settled")
        self.save_input("FAIL")
        event = engine.Event("PostToolUse", "fresh", str(self.project), "", {})
        engine.followed_output(event, self.data, old, self.project)
        self.assertEqual(self.answered("Stop").get("decision"), "block")
        self.save_input("PASS")
        self.assertIsNone(self.answered("Stop").get("decision"))

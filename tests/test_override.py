"""What a project's .overwatch.json may say: whose file is read, the settings it gives watchers and the watchers it adds.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import json
import re
import unittest

from codex_hook import CodexHook, tool_script, write
import discovery
import engine


class OverrideTests(CodexHook):
    def test_enabled_false_runs_nothing(self) -> None:
        write(self.cwd / ".overwatch.json", json.dumps({"enabled": False}))
        output, _ = self.send_hook("SessionStart", source="startup")
        self.assertEqual(output, {})

    def test_override_with_group_write_permission_is_read(self) -> None:
        override = {"enabled": False}
        path = self.cwd / ".overwatch.json"
        write(path, json.dumps(override))
        path.chmod(0o664)
        self.assertEqual(discovery.read_override(self.cwd), override)

    def test_override_other_users_can_write_is_refused(self) -> None:
        path = self.cwd / ".overwatch.json"
        write(path, json.dumps({"enabled": False}))
        path.chmod(0o666)
        with self.assertRaisesRegex(discovery.ConfigurationError, "chmod o-w"):
            discovery.read_override(self.cwd)

    def test_invalid_override_warns_without_blocking_codex(self) -> None:
        write(self.cwd / ".overwatch.json", "not json")
        output, _ = self.send_hook("Stop", stop_hook_active=False)
        self.assertIn("systemMessage", output)
        self.assertNotIn("decision", output)

    def test_watchers_settings_configure_each_entry_by_name(self) -> None:
        write(self.cwd / "Cargo.toml", "[package]\n")
        settings = {"rust": {"baseline": ["cargo", "test", "--lib"], "env": {"RUST_BACKTRACE": "1"}},
                    "zanity": {"enabled": False}, "git": {"env": {"OVERWATCH_GIT_INTERVAL": "300"}}}
        write(self.cwd / ".overwatch.json", json.dumps({"watchers": settings}))
        watchers = {watcher["name"]: watcher for watcher in engine.find_watchers(self.cwd)}
        self.assertEqual(watchers["rust"]["baseline"], ["cargo", "test", "--lib"])
        self.assertEqual(watchers["rust"]["env"], {"RUST_BACKTRACE": "1"})
        self.assertNotIn("zanity", watchers)
        if "git" in watchers:
            self.assertEqual(watchers["git"]["env"], {"OVERWATCH_GIT_INTERVAL": "300"})

    def test_a_watchers_env_reaches_its_command(self) -> None:
        write(self.cwd / "Cargo.toml", "[package]\n")
        write(self.cwd / ".overwatch.json", json.dumps({"watchers": {"rust": {"env": {"OVERWATCH_FIXTURE": "set"}}}}))
        self.tool("cargo", "test tests::adds ... FAILED", 101)
        original = tool_script("test tests::adds ... FAILED", 101)
        guarded = original.replace("#!/bin/sh\n", '#!/bin/sh\n[ "$OVERWATCH_FIXTURE" = set ] || exit 0\n', 1)
        self.assertNotEqual(guarded, original, "the fake cargo does not read the variable; check tool_script's shebang")
        write(self.bin / "cargo", guarded, original)

        self.start_passing_session()
        started, _ = self.send_hook("PostToolUse")
        self.assertEqual(started["systemMessage"], "Overwatch: rust ✗ 1 failed: tests::adds")

    def test_invalid_watchers_settings_name_the_field(self) -> None:
        write(self.cwd / "Cargo.toml", "[package]\n")
        previous = None
        for settings, field in (({"rust": {"enabled": "no"}}, "watchers.rust.enabled"),
                                ({"rust": {"interval": 5}}, "unknown fields ['interval']"),
                                ({"rust": {"env": {"A": 1}}}, "watchers.rust.env"),
                                ({"rust": {"timeout": True}}, "field 'timeout'"),
                                ({"rust": {"timeout": 0}}, "field 'timeout'"),
                                ({"rust": {"settle": "1s"}}, "field 'settle'"),
                                ([], "'watchers'")):
            text = json.dumps({"watchers": settings})
            write(self.cwd / ".overwatch.json", text, previous)
            previous = text
            with self.subTest(settings=settings), self.assertRaisesRegex(engine.ConfigurationError, re.escape(field)):
                engine.find_watchers(self.cwd)

    def test_a_custom_watcher_runs_beside_the_projects_own(self) -> None:
        write(self.cwd / "Cargo.toml", "[package]\n")
        lint = {"baseline": ["fake-lint"], "failure": r"^(\S+:\d+): error", "env": {"LINT_LEVEL": "strict"}, "timeout": 30}
        write(self.cwd / ".overwatch.json", json.dumps({"baseline": ["cargo", "test", "--lib"], "watchers": {"lint": lint}}))
        self.tool("cargo", "test result: ok. 1 passed", 0)
        self.tool("fake-lint", "src/add.rs:3: error: unused variable", 1)

        watchers = {watcher["name"]: watcher for watcher in engine.find_watchers(self.cwd)}
        self.assertEqual({field: watchers["lint"][field] for field in lint}, lint)
        self.assertEqual(watchers["rust"]["baseline"], ["cargo", "test", "--lib"])
        self.start_passing_session()
        started, _ = self.send_hook("PostToolUse")
        self.assertEqual(started["systemMessage"], "Overwatch: lint ✗ 1 failed: src/add.rs:3")

    def test_a_custom_watcher_needs_no_marker_and_can_be_turned_off(self) -> None:
        lint = {"argv": ["lint", "--watch"], "summary": "^done", "failed": "[1-9]"}
        previous = None
        for settings, expected in ((lint, True), ({**lint, "enabled": False}, False)):
            text = json.dumps({"watchers": {"lint": settings}})
            write(self.cwd / ".overwatch.json", text, previous)
            previous = text
            with self.subTest(settings=settings):
                self.assertEqual("lint" in [watcher["name"] for watcher in engine.find_watchers(self.cwd)], expected)

    def test_an_invalid_custom_watcher_names_what_to_fix(self) -> None:
        """An entry that names no command, could never report a failure, or takes another watcher's name is refused."""
        lint = {"baseline": ["lint"]}
        cases = (
            ({"watchers": {"pyhton": {"enabled": False}}}, "watchers.pyhton is not one of overwatch's own"),
            ({"watchers": {"lint": {"argv": [], "baseline": []}}}, "needs argv or baseline"),
            ({"watchers": {" ": lint}}, "blank name"),
            ({"watchers": {"lint": {"argv": ["lint", "--watch"]}}}, "needs summary and failed"),
            ({"watchers": {"lint": {**lint, "summary": "^done"}}}, "needs summary and failed"),
            ({"watchers": {"lint": {**lint, "failed": "error"}}}, "needs summary and failed"),
            ({"watchers": {"lint": {**lint, "failure": "("}}}, "invalid regular expression"),
            ({"watchers": {"lint": {**lint, "failure": "^error"}}}, "has no group"),
            ({"watchers": {"lint": {**lint, "marker": "lint.toml"}}}, "unknown fields ['marker']"),
            ({"name": "lint", **lint, "summary": "^done", "failed": "error", "watchers": {"lint": lint}}, "already the name"),
        )
        previous = None
        for override, problem in cases:
            text = json.dumps(override)
            write(self.cwd / ".overwatch.json", text, previous)
            previous = text
            with self.subTest(problem=problem, override=override), self.assertRaisesRegex(engine.ConfigurationError, re.escape(problem)):
                engine.find_watchers(self.cwd)


if __name__ == "__main__":
    unittest.main()

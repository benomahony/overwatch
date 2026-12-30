"""How overwatch's parts fit together, which no one behaviour test pins down: each host's adapter hands every event to
the project's daemon, which alone runs the engine, and none starts the engine to answer an event.

Copyright (c) 2026 benomahony. SPDX-License-Identifier: MIT
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import unittest

import paths
from daemons import data_directory

# A Python script a JavaScript client resolves beside itself, which is the only way it can find one to start.
RESOLVED_SCRIPT = re.compile(r"new URL\(\"\./([\w-]+\.py)\"")
# The modules engine/client.py may import: the standard library's quick ones, so a command hook that loads it starts
# about as fast as Python does.
CLIENT_MODULES = {"__future__", "fcntl", "hashlib", "json", "os", "signal", "socket", "subprocess", "sys", "time"}
# A call the Claude Code plugin makes on $, the runtime that is its only way to reach anything outside itself.
ENGINE_CALL = re.compile(r"\$\.(\w+)\.(\w+)")
# What the Claude Code plugin may ask of its runtime: connect to the daemon and ask it over its socket, and tell the
# agent and the person what it answers, drawing the terminal's status line. Starting a watcher, or reading a project's files, is the daemon's.
CLAUDE_CALLS = {"clock.after", "clock.sleep", "http.fetch", "plugin.root", "process.run", "prompt.submit", "session.append",
                "session.cwd", "session.id", "ui.invalidate", "ui.resolve", "ui.status", "ui.toast"}
# A Python script the Claude Code plugin names in the plugin's engine directory.
ENGINE_SCRIPT = re.compile(r"/engine/([\w-]+\.py)")
# A file the engine reads to find a project's watchers, which only the daemon may read.
ENGINE_FILES = re.compile(r"watchers\.json|\.overwatch\.json")
# How the Neovim plugin starts a process, which it does only to ask daemon.py connect where the daemon answers.
NVIM_PROCESS = re.compile(r"\bvim\.system\b|\bvim\.fn\.(?:jobstart|system)\b|\bvim\.uv\.spawn\b|\bio\.popen\b")
# What makes a hook slow, as Python's audit events name it: starting a process and sleeping. One event connects once.
CONNECT = "socket.connect"
SLOW_EVENTS = {"os.exec", "os.fork", "os.forkpty", "os.posix_spawn", "os.system", "subprocess.Popen", "time.sleep"}
# Runs the script it is given as Python would, then writes to stderr the modules the script loaded and the audit events
# it raised. It imports nothing before the script ends, so the script is seen to load whatever it needs.
OBSERVER = """
import sys
script, events, before = sys.argv[1], [], set(sys.modules)
sys.addaudithook(lambda event, _: events.append(event))
with open(script) as file:
    code = compile(file.read(), script, "exec")
exec(code, {"__name__": "__main__", "__file__": script})
observed = {"modules": sorted(set(sys.modules) - before), "events": list(events)}
import json
print(json.dumps(observed), file=sys.stderr)
"""


def source(relative: str) -> str:
    """The text of the file at relative, a path inside the repository."""
    path = paths.ROOT / relative
    assert path.is_file(), f"{relative} is not a file in {paths.ROOT}; name a source file of overwatch"
    text = path.read_text()
    assert text.strip(), f"{relative} is empty; it should hold an adapter's source"
    return text


def imported(relative: str) -> set[str]:
    """The top-level name of every module the Python file at relative imports, wherever in the file it does."""
    tree = ast.parse(source(relative), relative)
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert all(name.isidentifier() for name in names), f"{relative} imports {names}, which are not all module names"
    assert isinstance(tree, ast.Module), f"{relative} did not parse as a module"
    return names


def loaded_by(names: set[str]) -> set[str]:
    """Every module Python holds once it has imported names, those it loads to start among them."""
    assert names and all(name.isidentifier() for name in names), f"loaded_by was given {names}; name top-level modules"
    program = f"import {', '.join(sorted(names))}, sys; print(*sys.modules)"
    result = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True, check=True, timeout=30)
    modules = set(result.stdout.split())
    assert names <= modules, f"importing {names} loaded only {modules}"
    return modules


def observed(script: str, stdin: str, env: dict[str, str]) -> tuple[set[str], list[str]]:
    """The modules the Python script loads, and the audit events it raises in order, as it answers stdin."""
    assert os.path.isfile(script), f"observed was given {script}; pass the path of a Python script"
    result = subprocess.run([sys.executable, "-c", OBSERVER, script], input=stdin, env=env, capture_output=True, text=True, check=True, timeout=30)
    seen = json.loads(result.stderr)
    assert seen["events"], f"{script} raised no audit event, so nothing observed it"
    return set(seen["modules"]), seen["events"]


def warm_codex_hook(test: unittest.TestCase) -> tuple[str, str, dict[str, str]]:
    """The Codex hook's script, an unprotected PreToolUse event from a git project whose only watcher passes at once,
    and the environment to run it in, once the hook has answered that event, so the project's daemon is running."""
    project, data = data_directory(test), data_directory(test)
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    (project / ".overwatch.json").write_text(json.dumps({
        "name": "fixture", "baseline": [sys.executable, "-c", "print('RESULT: PASS')"], "summary": "^RESULT:.*$",
        "failed": "FAIL", "watchers": {"zanity": {"enabled": False}, "git": {"enabled": False}}}))
    event = json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(project), "tool_name": "Read", "tool_input": {}})
    env = {**os.environ, "OVERWATCH_DATA": str(data)}
    hook = str(paths.ROOT / "integrations" / "codex.py")
    answer = subprocess.run([sys.executable, hook], input=event, env=env, capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(answer.stdout) == {}, f"the hook answered an unprotected Read with {answer.stdout}; it should say nothing"
    assert any(data.glob("daemon-*.lock")), f"the hook started no daemon in {data}"
    return hook, event, env


class ArchitectureTests(unittest.TestCase):
    def test_the_in_process_hosts_ask_the_daemon_instead_of_starting_the_engine(self) -> None:
        checker = source("engine/check.js")
        self.assertEqual(RESOLVED_SCRIPT.findall(checker), ["daemon.py"])
        self.assertIn("node:net", checker)

    def test_the_in_process_adapters_start_no_process_of_their_own(self) -> None:
        for adapter in ("integrations/opencode.js", "integrations/pi.js"):
            with self.subTest(adapter=adapter):
                self.assertNotIn("child_process", source(adapter))

    def test_the_claude_plugin_reaches_only_its_daemon(self) -> None:
        modules = sorted(path.relative_to(paths.ROOT).as_posix() for path in (paths.ROOT / "hooks").glob("*.ts"))
        calls = {f"{noun}.{verb}" for module in modules for noun, verb in ENGINE_CALL.findall(source(module))}
        self.assertLessEqual(calls, CLAUDE_CALLS)
        self.assertIn("http.fetch", calls)
        self.assertEqual({script for module in modules for script in ENGINE_SCRIPT.findall(source(module))}, {"daemon.py"})

    def test_the_neovim_plugin_reaches_only_its_daemon(self) -> None:
        modules = sorted(path.relative_to(paths.ROOT).as_posix() for path in (paths.ROOT / "lua").rglob("*.lua"))
        self.assertEqual(modules, ["lua/overwatch/init.lua"])
        plugin = source("lua/overwatch/init.lua")
        self.assertEqual(set(ENGINE_SCRIPT.findall(plugin)), {"daemon.py"})
        self.assertEqual(len(NVIM_PROCESS.findall(plugin)), 1)
        self.assertIn("new_pipe", plugin)
        self.assertIsNone(ENGINE_FILES.search(plugin))

    def test_the_codex_hook_loads_only_the_client_of_the_daemon(self) -> None:
        self.assertEqual(imported("integrations/codex.py") - {"__future__", "sys", "os"}, {"client"})
        self.assertLessEqual(imported("engine/client.py"), CLIENT_MODULES)

    def test_the_codex_hook_loads_only_quick_modules_to_ask_a_warm_daemon(self) -> None:
        modules, _ = observed(*warm_codex_hook(self))
        self.assertIn("client", modules)
        self.assertLessEqual(modules - {"client"}, loaded_by(CLIENT_MODULES - {"subprocess"}))

    def test_the_codex_hook_asks_a_warm_daemon_once_without_waiting_or_starting_a_process(self) -> None:
        _, events = observed(*warm_codex_hook(self))
        self.assertEqual(events.count(CONNECT), 1)
        self.assertEqual(SLOW_EVENTS & set(events), set())


if __name__ == "__main__":
    unittest.main()

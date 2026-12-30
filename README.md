# overwatch

Watchers for agentic engineering.
overwatch runs your project's tests beside Claude Code, Codex, OpenCode, Pi, or Neovim and hands failures back immediately, so the agent fixes what it broke before it moves on.
The [site](https://benomahony.github.io/overwatch/) has this README as pages.

With Claude Code:

- **Idle session:** a failing build starts a turn with the failure.
- **Running turn:** the failure joins that turn, read at the agent's next step.
- **End of a turn:** the turn waits up to ten seconds for the checks. When they take longer it ends, and a failure of the agent's then starts a turn.
- **Back to green:** the agent is told during a turn; otherwise the status line shows it.
- The status line always shows the latest result, for example `overwatch zig ✓ 4/4 steps succeeded; 48/48 tests passed`.
  In a Claude Code terminal a passing check has a green tick, a failing one is red and comes first, and long results wrap.

With Codex, overwatch runs the full suite when a session starts, checks again after tools change the workspace, and reports new failures after edits.
Completion remains guarded until those failures clear, including during a Stop-hook continuation.
Tools remain available for investigation and fixes.
A change made outside Codex is picked up with the next prompt.
Overwatch supplies transient status text while each check runs, though not every Codex surface renders it, and a concise visible warning for each distinct new failure, with full output saved to a log file.
Existing failures form the session baseline, with a compact triage notice and full logs saved separately.
They do not block Stop unless the inherited-finding policy requires it.
Codex's status line does not currently accept persistent plugin-defined fields.
Codex does not currently let a plugin start a new turn in an idle session, so that is the one difference from the Claude Code behavior above.

With OpenCode, overwatch checks the project at session start, before model calls, and after editing tools.
OpenCode 1 appends a red report to the editing tool's result and warns if the session goes idle.
OpenCode 2 also queues one correction pass when the session tries to settle while red.

With Pi, overwatch runs the full suite at session start, adds failures to editing tool results, keeps the latest failure in Pi's status line, and requests a correction pass whenever guarded failures remain at settlement.

With Neovim, the same long-running watchers put failures in the quickfix list and expose their latest result to status lines, with no agent involved.

Every integration runs the whole suite once to establish the session baseline.
Existing failures remain visible in status and a triage inventory; only regressions against that baseline demand a correction.

A result that changes when the session has made no edit since the previous one comes from another process, such as a second agent or an editor working in the same tree.
Claude Code, Codex, and OpenCode 2 say so in place of "failed after the latest change".
Claude Code tells the agent at its next turn rather than waking it, and Claude Code and OpenCode 2 submit at most one correction for such changes however often they arrive.
Completion stays guarded until the failure clears.
Pi and OpenCode 1 check only after the session's own edits and at settlement, so they cannot tell such a change from the session's until then.

In Claude Code, the watcher starts with an interactive session, survives `/clear`, and stops when the session ends. overwatch looks for watchers again as each turn starts and completes, so a project scaffolded mid-session (`uv init`, `zig init`), or a sub-project added to one, is watched by its next turn at the latest.
A watcher that exits is restarted at once, and the status line says so instead of keeping the last result; one that could not start, or exited within 30 seconds of starting, waits 30 seconds first, then 60.
After three such quick exits in a row overwatch stops restarting it on its own and tries again only as turns start, at most every 30 seconds.
The agent is told during a turn whenever the watcher exits, and woken with what the watcher last printed when overwatch gives up.
Setting `"enabled": false` in `.overwatch.json` takes effect at the next check, with no restart.
Changing a running watcher in `.overwatch.json`, its command or any of its settings, stops it and starts it again on the new ones before the next check reads a result; saving the file unchanged leaves it running.

## Watchers

| Language | Project marker | Full run first | Watcher |
| --- | --- | --- | --- |
| zig | `build.zig` | the watcher's first build | `zig build -Doptimize=fast test --watch` |
| python | `pyproject.toml`, with `uv` on `PATH` | `uv run --with pytest --with pytest-testmon pytest --testmon-noselect` | `uv run --with pytest --with pytest-watcher --with 'watchdog<7' --with pytest-testmon ptw . --patterns '**/*.py' --testmon` |
| python | `pyproject.toml`, with `pytest` on `PATH` | `pytest` | none: reruns the full run after edits |
| js | `node_modules/.bin/vitest` | the watcher's first run | `npx --no -- vitest watch` |
| js | `node_modules/.bin/jest` | the watcher's first run | `npx --no -- jest --watchAll` |
| js | `bun.lock` or `bun.lockb` | the watcher's first run | `bun test --watch` |
| deno | `deno.json` or `deno.jsonc` | the watcher's first run | `deno test --watch` |
| go | `go.mod`, with `gotestsum` on `PATH` | `gotestsum -- ./...` | `gotestsum --watch` |
| go | `go.mod` | `go test ./...` | none: reruns the full run after edits |
| rust | `Cargo.toml` | `cargo test` | none: reruns the full run after edits |
| swift | `Package.swift` | `swift test` | none: reruns the full run after edits |

Each language's rows are alternatives, tried in order: the first whose marker, and tool if it names one, is present runs.
So a JS project runs the vitest or jest it has installed, ahead of `bun test`, Go uses gotestsum's watcher when it is installed, and a Python project without uv runs the `pytest` on `PATH`.
A polyglot project runs a watcher for every language it has, side by side, each with its own part of the status line, for example `overwatch go ✗ 1 failed: TestAdd · overwatch rust ✓ passed`.

A language the project's root lacks is looked for in its sub-projects, the folders up to two levels down, leaving out hidden ones and those `search` in `watchers.json` names (`node_modules`, `target`, `vendor`, `dist`, `build` and the like).
Each folder that has the language gets a watcher of its own, run in that folder and named after it, `overwatch go services/api ✗ 1 failed: TestAdd`, unless a folder above it has it already.
A language at the root covers the whole project, as a Cargo workspace or a JS monorepo with its runner installed at the root does.

A command with no watcher of its own is read by its exit code, so a compile error fails it as surely as a failing test.
Any full run that exits nonzero without printing its summary line counts as failed too, rather than going unreported.
Colour codes are stripped before anything is read, since some tools (deno) print them even into a pipe.

When a build fails, overwatch names the failing tests (or compile errors, where the tool prints them on one line, such as Rust's `error[E0308]: mismatched types`) at the top of the agent's report, and the first of them in the status line: `overwatch python ✗ 1 failed, 2 passed in 0.03s: tests/test_add.py::test_add`.
A report longer than about 8,000 characters keeps its first quarter and the rest from its end, where cargo, go and pytest print what failed and why.

Before allowing completion or a protected action, the daemon checks that the workspace still matches the files the checks started on.
It reuses standalone suite results for unchanged files and reads the latest watcher publications even when the files have not changed.
A follower cannot replace a newer result from the same daemon or mark an edit as checked.

If the workspace changes, the daemon restarts watch commands, including those without a baseline, and runs any configured full suite first.
While clients wait for a result, the daemon looks for such a change every two seconds, once for all of them, and tells them of a new result as soon as it has one.
A watch-only command must produce a result on startup or it will time out.
The fingerprint covers tracked and non-ignored untracked files, except untracked testmon databases and Python bytecode caches.
It uses paths, sizes and modification times, with file contents for `.overwatch.json` so an unchanged save leaves watchers running.
If edits overtake three attempts, completion and protected actions wait for another check, and the refusal names the files that changed.
A check that writes a file git neither tracks nor ignores, such as a coverage report, changes the workspace each time it runs, so add what it writes to `.gitignore`.

Python's watch command keeps watchdog, which tells pytest-watcher of each save, below version 7: on Linux, 7.1.1 given `.` misses every save in a subdirectory.
Keep `watchdog<7` in a watch command of your own that gives `ptw` a `.`.

Python's watch command runs pytest under `--testmon`, which traces every call, so a wall-clock test, one asserting `took 87ms (limit: 50ms)` or reading `elapsed` or `perf_counter`, can fail in watch mode with nothing wrong in the code.
Overwatch still reports such a failure, and adds a line saying that testmon slows it.
To keep timing tests to the full run, mark them, for example with `@pytest.mark.performance`, and give the watch command `-m "not performance"` in `.overwatch.json`:

```json
{
  "watchers": {
    "python": { "argv": ["uv", "run", "--with", "pytest", "--with", "pytest-watcher", "--with", "watchdog<7", "--with", "pytest-testmon", "ptw", ".", "--patterns", "**/*.py", "--testmon", "-m", "not performance"] }
  }
}
```

In every project, whatever its marker, zanity runs beside the test watcher whenever `zanity` is on `PATH`, as `zanity check . --production --semantic --watch --no-color --json` (zanity 0.7.35 or later).
`--production` runs every rule, and `--semantic` adds the embedding rules, which need the embeddings server `[semantic]` in `zanity.toml` names, by default llama-server at `http://127.0.0.1:9931`.
Without that server zanity reports no result, so leave `--semantic` out with `"watchers": { "zanity": { "argv": ["zanity", "check", ".", "--production", "--watch", "--no-color", "--json"] } }` in `.overwatch.json`.
overwatch reads each run from the JSON record zanity prints for it, taking the verdict from the run's totals and the failures from its findings, so a change to zanity's summary for people changes nothing.
Any error or warning it reports counts as a failure, handed to the agent like a failing build, and the status line shows both results, for example `overwatch zig ✓ 4/4 steps succeeded; 48/48 tests passed · overwatch zanity ✓ checked 12 files, no issues found`.
Codex, OpenCode, and Pi run the same command after a change, at the same time as each language's suite, and stop it after its first report.
Add another checker to `checkers` in `watchers.json`, its `marker` naming the executable to look for on `PATH`.

In a project whose branch tracks an upstream, the git checker runs beside them whenever `git` is on `PATH`.
Every 60 seconds it fetches and lists the upstream commits the branch lacks, so on trunk the agent hears as soon as `main` moves, for example `overwatch git ✗ origin/main has 2 new commits; pull and rebase: 1084b40 Add the jest runner +1 more`.
Each new commit is a failure of its own, so commits already upstream when the session starts are inherited and only those that land during it ask for a correction; pulling or rebasing moves HEAD, which takes a fresh baseline.
A branch with no upstream, or a detached HEAD, passes with `no upstream to track`.
Codex, OpenCode, and Pi fetch once after each change, like zanity.
Set `OVERWATCH_GIT_INTERVAL` in its `env` to poll at another interval in seconds.

In a project with a remote on GitHub, the ci checker follows GitHub Actions on the branch yours tracks, whenever `gh` is on `PATH`.
Every 60 seconds it reads the latest completed run of each workflow there, so a workflow that starts late, such as a benchmark dispatched after a release, is heard after the others have passed.
It follows the upstream branch, not `HEAD`, which has no runs until it reaches the remote.
A failure names the workflow, the job, the commit and the run's address, for example `overwatch ci ✗ CI failed on main: Bench: 5be0a5bb5ebe Bench / JavaScript https://github.com/benomahony/zanity/actions/runs/50901884735`.
Each failure is told once, including one that was there when the session started, and stays out of the triage inventory.
Only a failure on a commit the session made guards completion, until the workflow passes or the session commits again; any other is reported without guarding, whatever `gate.inherited` says.
A cancelled or skipped run leaves the verdict before it, and runs of pull requests are not followed.
When `gh` is not logged in, is rate limited or cannot reach GitHub, the agent is told once and nothing is guarded.
Set `OVERWATCH_CI_INTERVAL` in its `env` to poll at another interval in seconds, or turn it off with `"watchers": { "ci": { "enabled": false } }`.

Add a language by adding an entry to `watchers` in `watchers.json`, the one table every integration reads.
An entry names its marker file, its command, optionally a command that runs the whole suite once first, the line that closes one build's report, and the pattern on that line that means it failed.
Optionally: `language`, to make it an alternative to the entries before it with the same one; `requires`, an executable that must be on `PATH`; `result`, the line to show when the build's result comes before the line that closes its report; and `failure`, a pattern matching each failing test, named by every group that matched, joined by a space.
An entry with no watch command may leave out the summary and be read by its exit code.
Patterns are JavaScript regexes, written as JSON strings.
The daemon waits for one second of watcher inactivity by default, checking output, processes and CPU time before collecting reports.
A command that outlives its `timeout` reports a timeout failure.

## Per-project override

`.overwatch.json` at the project root, every field optional.
Claude Code, Codex, OpenCode, Pi, and Neovim all read it through the project's daemon; `summary` and `failed` are regular expressions.

```json
{
  "enabled": true,
  "argv": ["zig", "build", "test", "--watch"],
  "baseline": ["zig", "build", "test"],
  "summary": "^Build Summary:.*$",
  "failed": "failed"
}
```

`"enabled": false` turns overwatch off for that project, zanity included; `"baseline": []` skips the full run first.
The other fields apply to one test watcher alone: in a polyglot project or a monorepo, the first language in the table above that the project has, at its root or in a sub-project.
The override is read only at the project's root.
Overwatch runs the project's own test commands, so open only projects you trust.

`watchers` configures any entry of `watchers.json` by its name, test watchers and checkers alike, in a polyglot project or a monorepo too, where a sub-project's watcher takes its entry's settings.
Each takes `enabled`, `argv`, `baseline`, `summary`, `failed`, `env`, variables set for its commands over overwatch's own and merged over the entry's, `timeout`, the seconds a check may run before it reports `timeout`, 540 unless set, and `settle`, the seconds a watch command must stay inactive before Codex, OpenCode, and Pi take its latest report as covering the files, 1 unless set, for a tool that waits longer than that before it rebuilds; the top level takes `timeout` and `settle` too, for the project's own watcher.
A check that times out has a new failure, never inherited, and holds completion and protected actions like any other.
Every host honours `timeout`, since the daemon runs every check.
An entry turned off gives way to the next of its language, so turning off `vitest` runs `jest` or `bun` when the project has one.
The top-level fields above apply after these.
Codex, OpenCode, and Pi refuse a setting of the wrong type, or a field it does not take, and name it.

```json
{
  "watchers": {
    "git": { "env": { "OVERWATCH_GIT_INTERVAL": "300" } },
    "zanity": { "enabled": false },
    "python": { "baseline": ["uv", "run", "pytest", "-m", "not slow"] }
  }
}
```

A project with no marker file is watched when its override names `summary`, `failed`, and `argv` or `baseline`; `name` labels it in the status line.
With no `argv`, overwatch needs no watch tool: it reruns `baseline` itself after the agent's edits (Edit, Write, MultiEdit, NotebookEdit or Bash calls) go quiet.
An edit made while the suite runs stops that run and starts another, so the agent never hears a result its later edits have already overtaken.
Edits made outside the session are picked up at the agent's next edit.
This repository watches its own tests that way:

```json
{
  "name": "plugin",
  "baseline": ["claude", "plugin", "test", "."],
  "summary": "^ \\d+ fail$",
  "failed": "^[1-9]\\d* fail$"
}
```

### Custom watchers

Any other name under `watchers` defines a watcher of your own, for a linter, a type checker, or any command that can fail:

```json
{
  "watchers": {
    "typecheck": {
      "argv": ["npx", "tsc", "--noEmit", "--watch", "--preserveWatchOutput"],
      "summary": "Found \\d+ errors?\\. Watching for file changes\\.$",
      "failed": "Found [1-9]",
      "failure": "^(\\S+\\(\\d+,\\d+\\): error TS\\d+)"
    },
    "lint": { "baseline": ["ruff", "check", "--output-format", "concise"], "failure": "^(\\S+:\\d+:\\d+: \\S+)" }
  }
}
```

It runs at the project's root beside the project's other watchers, in every host, with no marker file needed, and its name labels it in the status line and in the `checks` of a protected action.
`argv` is a command that keeps running and reports again after each change; `baseline` is one that runs once and exits, rerun after edits when there is no `argv`, or run first when there is.
A custom watcher needs at least one of them.
Commands run without a shell, so write `["sh", "-c", "cd web && npm run lint"]` for shell syntax or another directory.

`summary` matches the line that ends each run, and `failed` the part of that line that means the run failed.
`argv` needs both; a `baseline` alone may leave out both and be read by its exit code.
`failure` names each failing item by its groups, so overwatch can tell a new failure from an inherited one; without it, only the summary is compared.
`result` matches the line to show when that is not the `summary` line.
These two can be set on overwatch's own watchers as well, and `enabled`, `env`, `timeout` and `settle` work here as they do there.

A custom watcher added, changed, or removed mid-session takes effect at the next check.
A name that is neither one of overwatch's own nor given a command is refused, so a misspelt name is reported rather than ignored.

### Legacy-code triage

A legacy project can start with thousands of errors.
Overwatch records the first result of each check as inherited backlog and sends one short notice with the inventory path.
It saves all named issues and the full original output outside the conversation.
An issue leaves the inventory once its check no longer reports it, and is listed again if it comes back.
The agent is told once of each issue that was fixed and came back, in case it undid the fix by accident; that never holds completion by itself, so a fix that makes something else worse can be reverted.
Fixing that backlog is deliberate work; by default, it does not prevent ordinary tools or Stop events.
New failures keep completion guarded, even if other errors were already present.
Updating results never replaces the initial baseline with new failures.
A pull or checkout that moves HEAD under the session brings in failures the agent did not make, so each check reruns and its next result becomes the baseline; in Claude Code, unless the agent edits first.
A move made only by commits, which bring in no files, keeps the baseline, so an edit committed in the same step as the check breaks is still a new failure.
Overwatch reads the HEAD reflog to tell the two apart; when it cannot, the move takes a fresh baseline.
So does a step whose shell command runs a git operation that can bring in files (`merge`, `pull`, `cherry-pick`, `rebase`, `checkout`, `submodule` and the like) or `gh pr checkout`, `gh pr merge` or `gh repo sync`, even when it ends in a commit, as `git merge --squash` does.
Overwatch reads the command as a shell does: operators, parentheses, `$(…)`, backticks and `sh -c` scripts are followed, and quoted text, such as a commit message that names a merge, is not a command.
A command that hides such an operation in a script file, a git alias, or a command substitution inside double quotes is read as a commit.
Also in Claude Code, the first full run can still be going when the agent starts editing; edits made during it are rechecked once it ends, and that first result is no baseline, since it may hold those edits, so every failure it reports counts as new.

Inspect a small batch from the inventory path in the notice:

```sh
python3 engine/triage.py /path/from/notice.baseline.json --limit 20
python3 engine/triage.py /path/from/notice.baseline.json --check go --match TestAdd --limit 10
python3 engine/triage.py /path/from/notice.baseline.json --offset 20 --limit 20 --json
```

Run the script from your Overwatch checkout or use its installed absolute path.
`--check` matches the check, command, or subproject; `--match` searches issue names, both without case sensitivity.
The view groups by check and pages the inherited issues that remain, with links to the full original logs.
It does not rerun checks or silently accept new regressions.
When a runner does not name individual issues, the inventory contains its summary and full log instead.
An increase in its reported error, warning, or failure counts is treated as a regression; a replacement issue with the same count cannot be distinguished without issue names.

### Failure gates and protected actions

Failure notifications and permission decisions are separate.
Listing, searching, reading, editing, and running checks are ordinary operations: a red check does not deny them or launch a check before they run.
Post-tool notifications never deny a tool.
Completion stays guarded until the relevant failures clear; deduplicating a notification does not clear that gate.
Warnings retain each check's existing failure policy, including Zanity warnings.

There are no protected tool actions by default.
Configure specific actions in the repository's `.overwatch.json`:

```json
{
  "gate": {
    "inherited": "allow",
    "protected_actions": [
      { "tool": "Bash", "command": "\\bgit\\s+push\\b", "checks": ["zanity"] },
      { "tool": "Publish", "checks": ["zanity", "go"] }
    ]
  }
}
```

Tool names match without case sensitivity; use the tool name your agent sends, such as `Bash`, `bash`, or `exec_command`.
An optional `command` regular expression matches its `command` or `cmd` argument.
Use syntax supported by both Python and JavaScript.
Protect the specific publication or deployment command rather than the whole shell tool, so repairs remain possible.
Without `command`, the rule protects the entire named tool.
`checks` selects watcher names or languages; an omitted or empty list selects all checks.
An unrelated failed check does not block an action scoped to passing checks.
Every protected attempt checks the failure state independently, so a prior denial does not grant the next attempt.

`inherited` defaults to `"allow"`, preserving backlog triage.
Set it to `"block"` to require inherited findings to clear before completion or protected actions.
Ordinary operations remain available under either policy.
A successful check clears its gate; it does not clear failures from other checks.
Environment errors retain their existing reporting behavior.

Command hooks use `PreToolUse` only for protected-action permission decisions and `Stop` for completion.
Ordinary pre-tool hooks return an empty response without rerunning checks.
Claude Code's in-process plugin denies protected tools before execution and replaces guarded completion with a correction request.
When the checks take longer than ten seconds, the turn ends without waiting and the correction request follows once they fail.
It requests another correction for the same findings only after a tool call completes.
Repeated completion attempts remain guarded without queuing duplicate corrections.
Aborted or unsuccessful turns may settle.
After interruption, automatic wakeups wait until another turn starts.
Protected tools remain guarded.
OpenCode and Pi use their before-tool hooks for protected actions.
Reload the plugin after updating hook definitions; Codex may require renewed hook trust.

### One daemon for each codebase

Every client in a project, whether Claude Code, Codex, OpenCode, Pi or Neovim, uses the same daemon, so each check runs once and they all see the same result.
A Git worktree has files of its own, so it has a daemon of its own.

The daemons keep their sockets and each session's state in `~/.cache/overwatch`.
To keep them elsewhere, set `OVERWATCH_DATA` to an absolute path in the environment of every client; one without it uses a daemon of its own.

## Install

### Claude Code

```sh
/plugin install overwatch --marketplace benomahony/overwatch
```

From a local checkout:

```sh
claude plugin marketplace add ~/Code/open_source/overwatch
claude plugin install overwatch@overwatch
```

### Codex

```sh
codex plugin marketplace add benomahony/overwatch
codex plugin add overwatch@overwatch
```

Restart Codex, run `/hooks`, and trust the Overwatch hooks.
Codex requires renewed trust whenever a hook definition changes.

From a local checkout:

```sh
codex plugin marketplace add /absolute/path/to/overwatch
codex plugin add overwatch@overwatch
```

### OpenCode

```sh
opencode plugin github:benomahony/overwatch
```

OpenCode 2 uses its expanded plugin command:

```sh
opencode plugin add github:benomahony/overwatch
```

From a local checkout, add the checkout to `opencode.json` as a `plugin` entry in OpenCode 1 or a `plugins` entry in OpenCode 2.

### Pi

```sh
pi install git:github.com/benomahony/overwatch
```

From a local checkout:

```sh
pi install /absolute/path/to/overwatch
```

Pi asks you to trust project-local extensions before loading them.
In non-interactive runs, pass `--approve` or save the trust decision.

### Neovim

```lua
vim.pack.add({ "https://github.com/benomahony/overwatch" })
```

The dedicated Neovim guide covers the quickfix list, status line, and commands.

## Neovim

The same checks run beside Neovim, with no agent involved: the plugin is a client of the project's overwatch daemon, the one the agent hosts use, so an editor and an agent in the same project share one set of watchers.
The plugin needs `python3` on `PATH` to start the daemon.
The latest result of each check is in `require('overwatch').status()`, and every failing build goes into one quickfix list (`:copen`), titled with the checks that failed and cleared of each one as it goes green.
After each save the daemon checks again: a watch command's next build, and a check with no `argv` run again.
When the daemon cannot read the project's watchers, the status line says why and the plugin tells you once.
It starts with Neovim in a git repository; `:OverwatchStart` and `:OverwatchStop` start and stop it.

```lua
vim.pack.add({ "https://github.com/benomahony/overwatch" })
require("lualine").setup({ sections = { lualine_x = { require("overwatch").status } } })
```

## Develop

The [behavior guide](https://benomahony.github.io/overwatch/behavior/) is generated from the Given/When/Then scenarios in [the acceptance catalog](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py).
Each implemented step is executable against an isolated repository and the real command hook.
Scenarios are grouped by capability, then feature, and each is tagged with the agents it is verified on.
Proposed scenarios are marked as proposed and do not count as passing tests.
Generation and CI checks run the implemented scenarios first; failing scenarios cannot publish a verified behavior page.

Add a scenario by composing `Scenario(title, capability, feature, tags).given(...).when(...).then(...)`, giving every step an action for each integration it runs on, such as `claude=World.claude_new_failure` or `codex=World.new_warnings`.
A scenario runs once per integration that has an action on every step.
Titles must be unique.
Use `status="proposed"` with no executable actions for a planned behavior.
Keep hook payloads, temporary paths, and test setup in the fixture rather than the prose.

The [Spec page](https://benomahony.github.io/overwatch/model/) embeds every TLA+ module as TLATeX typesets it, in reading order, with the source's own sections and comments.
The [Behavior page](https://benomahony.github.io/overwatch/behavior/#model-derived-integration-contracts) renders every host contract from the TLC fixtures and supports agent and text filters.

The [behavioral specification](https://github.com/benomahony/overwatch/blob/main/spec/README.md) covers every integration.
`Overwatch.tla` models baselines, workspace versions, buffered builds, and notification ordering.
`IntegrationContract.tla` specifies the six hosts' request/response behavior, independent inspection during checks, scoped guards, completion feedback, delivery, and lifecycle.
Both layers share `FailurePolicy.tla`.
Host differences are explicit: OpenCode 1 warns at idle, Pi continues, OpenCode 2 queues a correction, Codex and Claude guard completion, and Neovim has no agent gates.

TLC computes the expected observations for the result and host-contract replays; CI rejects stale generated fixtures.
The replays exercise production hooks, native callbacks, real shared-checker processes, held session locks, and the Neovim client against a real daemon.
The spec documents the model bounds, composition assumptions, and each host's observable channels.

```sh
python3 scripts/scenarios.py  # verify scenarios and regenerate the behavior guide
python3 scripts/scenarios.py --check  # verify scenarios and reject stale behavior docs
python3 docs/sync.py --write  # regenerate site pages from README and the verified behavior guide
uv run --no-project --python python3 --with pytest==9.2.0 --with pytest-xdist==3.9.0 python -m pytest -n auto tests  # as CI runs it, across every core
python3 -m unittest discover -s tests -p 'test_*.py'  # the same tests one at a time, with nothing to install
node --test tests/test_integrations.mjs
node --test tests/test_model_*.mjs  # native integration callbacks with the real checker, one file per integration
node --test tests/test_integration_contract.mjs  # scoped guards, contention, delivery, and lifecycle
node --test tests/test_agents.mjs  # pi, opencode and codex against a scripted model; npm install --no-save @copilotkit/aimock first
nvim --headless -l tests/overwatch_spec.lua
nvim --headless -l tests/integration_contract_spec.lua  # editor host contract
claude plugin validate .
claude plugin test .
claude --plugin-dir .
cd docs && zine                # the site, served locally
java -cp tla2tools.jar tlc2.TLC -metadir /tmp/tlc -config spec/Overwatch.cfg spec/Overwatch.tla  # model check the timing
python3 scripts/model_traces.py --jar /path/to/tla2tools.jar  # regenerate expectations after a model change
python3 scripts/model_traces.py --jar /path/to/tla2tools.jar --check  # reject stale expectations
python3 scripts/integration_traces.py --jar /path/to/tla2tools.jar  # regenerate all host contracts
python3 scripts/integration_traces.py --jar /path/to/tla2tools.jar --check
python3 scripts/spec_latex.py --jar /path/to/tla2tools.jar --check  # typeset every module for the PDF downloads; needs pdflatex
python3 scripts/markdown_format.py  # put each sentence of the Markdown in git on a line of its own; --check only lists
python3 scripts/timing.py gaps    # fit the gaps between edits in your Claude Code transcripts
python3 scripts/timing.py budget --first 300  # longest rerun time for a 10% slowdown at each max-ahead
```

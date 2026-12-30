# How Overwatch behaves

Generated from the executable scenarios in `tests/acceptance/catalog.py`.
Run `python3 scripts/scenarios.py` to verify the scenarios and regenerate this page.
Each capability groups the features that deliver it, and each scenario is tagged with the agents it is verified on.

## A failure blocks finishing, not fixing

### Repair stays open

#### Repair remains possible during failure

Tags: codex, repair, warnings.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L7)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent requests inspection and repair](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L106).
- **Then** [Inspection is allowed and repair is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L124).

#### Inspection never starts a check

Tags: codex, repair, check-execution.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L12)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **And** [The checker cannot start a new run](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L281).
- **When** [The agent requests inspection](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L288).
- **Then** [Inspection is allowed and no check starts](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L294).

#### Strict inherited-finding policy still permits inspection

Tags: codex, baseline, strict.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L18)

- **Given** [The inherited policy is block](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L179).
- **And** [The check reports only inherited findings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L172).
- **When** [The agent requests completion, publication and inspection](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L192).
- **Then** [Completion is guarded and publication is denied and inspection is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L186).

### Protected actions

#### Protected actions stay protected on every attempt

Tags: codex, protected-actions.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L24)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent requests publication twice](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L131).
- **Then** [Publication is denied and the denial names the failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L139).

#### Protected actions consult their relevant checks

Tags: codex, check-scope.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L29)

- **Given** [Publication selects a passing check](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L266).
- **And** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent requests completion, publication and inspection](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L192).
- **Then** [Publication is allowed and completion is guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L276).

#### Denied publication does not restart corrections

Tags: claude, completion, protected-actions.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L35)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [Each correction turn ends without tool work, then the agent requests publication repeatedly](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L133).
- **Then** [One correction is queued and publication is denied](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Completion

#### Completion stays guarded during a continuation

Tags: codex, completion.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L40)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent requests completion repeatedly](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L147).
- **Then** [Completion is guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L153).

## Only new failures count

### Legacy debt

#### Inherited debt does not absorb new failures

Tags: codex, baseline, regressions.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L45)

- **Given** [The check reports only inherited findings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L172).
- **When** [The agent requests completion, publication and inspection](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L192).
- **Then** [Completion is allowed and publication is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L200).
- **When** [A check finishes with another new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L205).
- **Then** [Completion is guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L212).

#### An inherited failure that was fixed and comes back is told once

Tags: codex, baseline, ratchet.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L52)

- **Given** [The check reports only inherited findings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L172).
- **When** [A check finishes passing, then the fix is reverted](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L218).
- **Then** [The agent is told once that the findings are back and completion is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L227).

#### A commit made with a failing edit does not hide the failure

Tags: codex, baseline, regressions, commits.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L57)

- **Given** [The project is committed and the check passes](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L244).
- **When** [One tool call brings a new failure and commits it](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L251).
- **Then** [The failure is reported as new and completion is guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L259).

### Changed-code cleanup

#### Editing a function activates its inherited findings

Tags: changed-code.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L62)

- **Given** A function has three inherited warnings and another function has twelve.
- **When** The agent changes the first function.
- **Then** Its three warnings require cleanup while the other twelve remain backlog.
- **And** Repair tools remain available while completion is guarded.

#### Changed code activates the cross-file findings it participates in

Tags: changed-code, cross-file.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L68)

- **Given** An inherited finding involves functions in two files.
- **When** The agent changes one of those participating functions.
- **Then** That cross-file finding requires cleanup while unrelated findings remain backlog.

#### Disabling a rule is not a resolution

Tags: rules, resolution.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L73)

- **Given** A finding requires cleanup in changed code.
- **When** Its rule is disabled or its source path is excluded.
- **Then** The finding is not recorded as fixed.

### Finding age

#### Moving a finding preserves its identity and age

Tags: identity, age.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L78)

- **Given** An inherited finding has a recorded identity and first-seen date.
- **When** Unrelated lines are inserted above it or the agent session restarts.
- **Then** Its identity and age remain unchanged and movement alone does not activate it.

#### Untouched debt escalates at its configured deadline

Tags: age, deadlines.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L83)

- **Given** An inherited finding has a project-configured deadline.
- **When** A check runs after that deadline.
- **Then** The finding escalates according to project policy without resetting its first-seen date.

### Runs on GitHub Actions

#### A workflow already red on GitHub is reported once

Tags: codex, ci, baseline.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L88)

- **Given** [A workflow failed on the upstream branch and another passed on the same commit](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L25).
- **When** [A session starts, then the agent requests completion](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L50).
- **Then** [The session is told once of the failed workflow's job with its run address and completion is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L62).

#### A run that fails on the session's own commit guards completion

Tags: codex, ci, completion.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L93)

- **Given** [The session has made a commit](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L39).
- **When** [A workflow fails on that commit, then the agent requests completion](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L69).
- **Then** [Completion is guarded and the denial names the failed workflow's job with its run address and completion is allowed once the session commits a fix](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L80).

## Each codebase's checks run once

### Shared daemon

#### Every client in a codebase shares one daemon

Tags: codex, daemon, clients.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L98)

- **Given** [An editor is connected to the project's daemon](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L54).
- **When** [A session starts in a directory inside the project](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L69).
- **Then** [The session joins that daemon and each check has started once](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L77).

#### Another worktree has a daemon of its own

Tags: codex, daemon, worktrees.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L103)

- **Given** [An editor is connected to the project's daemon](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L54).
- **When** [A session starts in another worktree of the repository](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L84).
- **Then** [The worktree has a daemon of its own](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L92).

## Passing checks release the gates

### Release

#### Successful checks release the failure gate

Tags: codex, recovery.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L108)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [A check finishes passing](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L159).
- **Then** [Completion is allowed and publication is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L166).

#### Passing checks release a queued correction

Tags: claude, completion, recovery.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L113)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turn starts, then a check finishes passing, then the agent requests publication](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [One correction is queued and publication is allowed and completion is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Multiple watchers

#### Gates follow each watcher's recovery

Tags: claude, completion, check-scope, recovery.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L118)

- **Given** [Two checks report new failures and publication selects one of them](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L245).
- **When** [The selected check finishes passing, then the agent requests publication, then the other check finishes passing](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Publication follows the selected check and completion follows every check](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

## The agent is told once, not repeatedly

### Retry limits

#### Corrections stop when no work occurs

Tags: claude, completion, retry-loop.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L123)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [Each correction turn ends without tool work](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [One correction is queued and completion is guarded and publication is denied](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### Inspecting in a correction turn does not repeat the correction

Tags: claude, completion, retry-loop, inspection.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L128)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [Each correction turn inspects without changing the findings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [One correction is queued and inspection is allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### Another process's changes give at most one correction

Tags: claude, completion, retry-loop, outside-changes.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L133)

- **Given** [The check passes](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L57).
- **When** [Another process's changes finish checks with different findings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [One correction is queued and the failure is attributed to another process and completion is guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Fresh corrections

#### A fresh correction follows when work resumes

Tags: claude, completion, repair.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L138)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [Each correction turn ends without tool work, then the person's next turn completes tool work](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L106).
- **Then** [Inspection is allowed and a second correction is queued](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### Changed findings give one fresh correction

Tags: claude, completion, new-findings.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L143)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [Each correction turn ends without tool work, then a check finishes with changed findings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L151).
- **Then** [Repair is allowed and a second correction is queued](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### A recovered failure can request correction again

Tags: claude, completion, failure-cycle.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L148)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turn starts, then a check finishes passing, then a check finishes with the same failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [A second correction is queued and completion is guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

## A stopped turn stays stopped until someone resumes it

### Interruption

#### An interrupted turn settles without a correction

Tags: claude, completion, interruption.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L153)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The turn is interrupted](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [No correction is queued and the turn ends](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### An interrupted correction stays stopped

Tags: claude, completion, interruption, retry-loop.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L158)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turn is interrupted](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [One correction is queued and the turn ends](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### API-error completion does not queue a correction

Tags: claude, completion, api-error, rate-limit.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L163)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The turn ends with an API error](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [No correction is queued and the turn ends](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### A user turn restores reporting after interruption

Tags: claude, completion, user-resume.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L168)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The turn is interrupted, then the person's next turn completes tool work](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Inspection is allowed and one correction is queued](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Sessions

#### A restarted session resets correction suppression

Tags: claude, session, restart.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L173)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turn is interrupted, then the session stops, then the session restarts](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [A second correction is queued](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### A resumed session resets correction suppression

Tags: claude, session, resume.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L178)

- **Given** [A check reports a new failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turn is interrupted, then the session resumes](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [A second correction is queued](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

## Projects choose how strict the gate is

### Modes and limits

#### Advisory mode reports failures without guarding

Tags: modes, advisory.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L183)

- **Given** The project runs overwatch in advisory mode.
- **And** A change introduces a new failure.
- **When** The agent tries to finish.
- **Then** Completion is allowed.
- **And** The agent is told of the new failure.

#### Strict mode waits for a result of the latest edit

Tags: modes, strict.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L190)

- **Given** The project runs overwatch in strict mode.
- **When** The agent edits and tries to finish before the checks have run on that edit.
- **Then** Completion is guarded until a result of the latest edit passes.

#### Edits wait while the agent is too far ahead of its checks

Tags: limits, max-ahead.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L195)

- **Given** The project allows the agent three edits ahead of its latest result.
- **And** Checks are still running on an earlier edit.
- **When** The agent attempts a fourth edit.
- **Then** The edit waits for a result.
- **And** Reading and running checks remain available.

#### Strict mode hands a lingering failure to a person

Tags: limits, red-budget.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L202)

- **Given** The project runs overwatch in strict mode with a budget of edits while red.
- **And** A new failure has been reported.
- **When** The agent spends its budget without clearing the failure.
- **Then** The turn stops and waits for a person instead of continuing.

#### A check that exceeds its time limit fails

Tags: limits, timeout.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L208)

- **Given** The project sets a time limit on checks.
- **When** A run exceeds it.
- **Then** The run is stopped and reported to the agent as a timeout.
- **And** A timeout is never recorded as inherited backlog.

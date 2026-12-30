# How Overwatch behaves

Generated from the executable scenarios in `tests/acceptance/catalog.py`.
Run `python3 scripts/scenarios.py` to verify the scenarios and regenerate this page.
Each capability groups the features that deliver it, and each scenario is tagged with the agents it is verified on.

## A failure blocks finishing, not fixing

### Repair stays open

#### Repair remains possible during failure

Tags: codex, repair, warnings.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L7)

- **Given** [A previously passing check now reports 29 warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent lists, searches, reads, edits, and runs check commands](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L106).
- **Then** [Every repair operation is allowed and the edited file can be read](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L124).

#### Inspection never starts a check

Tags: codex, repair, check-execution.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L12)

- **Given** [A previously passing check now reports 29 warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **And** [The checker is unavailable for a new run](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L266).
- **When** [The agent lists files](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L273).
- **Then** [Listing succeeds without rerunning or replacing the failed result](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L279).

#### Strict inherited-finding policy still permits inspection

Tags: codex, baseline, strict.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L18)

- **Given** [Inherited findings are configured to block](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L179).
- **And** [The session starts with 29 inherited warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L172).
- **When** [The agent attempts completion, publication, and inspection](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L192).
- **Then** [Completion and publication are denied while inspection remains available](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L186).

### Protected actions

#### Protected actions stay protected on every attempt

Tags: codex, protected-actions.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L24)

- **Given** [A previously passing check now reports 29 warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent attempts configured publication actions twice](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L131).
- **Then** [Every attempt is denied with the failing check's summary](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L139).

#### Protected actions consult their relevant checks

Tags: codex, check-scope.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L29)

- **Given** [Publication requires the passing Go check](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L251).
- **And** [The unrelated Zanity check develops 29 warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent attempts publication and completion](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L192).
- **Then** [Publication is allowed while overall completion remains guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L261).

#### Denied publication does not restart corrections

Tags: claude, completion, protected-actions.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L35)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [An empty correction remains guarded and publication is repeatedly denied](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L133).
- **Then** [Publication never executes and no further correction is submitted](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Completion

#### Completion stays guarded during a continuation

Tags: codex, completion.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L40)

- **Given** [A previously passing check now reports 29 warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The agent repeatedly tries to finish, including a Stop continuation](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L147).
- **Then** [Every completion attempt remains guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L153).

## Only new failures count

### Legacy debt

#### Inherited debt does not absorb new failures

Tags: codex, baseline, regressions.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L45)

- **Given** [The session starts with 29 inherited warnings under the default policy](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L172).
- **When** [The agent attempts completion and publication](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L192).
- **Then** [Completion and configured publication actions are allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L200).
- **When** [A change increases the warning count to 30](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L205).
- **Then** [The new failure guards completion](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L212).

#### A commit made with a failing edit does not hide the failure

Tags: codex, baseline, regressions, commits.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L52)

- **Given** [The project's files are committed and the session starts with a passing check](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L229).
- **When** [One shell step breaks the check and commits the change](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L236).
- **Then** [The failure is reported as new and Stop is refused](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L244).

### Changed-code cleanup

#### Editing a function activates its inherited findings

Tags: changed-code.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L57)

- **Given** A function has three inherited warnings and another function has twelve.
- **When** The agent changes the first function.
- **Then** Its three warnings require cleanup while the other twelve remain backlog.
- **And** Repair tools remain available while completion is guarded.

#### Changed code activates the cross-file findings it participates in

Tags: changed-code, cross-file.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L63)

- **Given** An inherited finding involves functions in two files.
- **When** The agent changes one of those participating functions.
- **Then** That cross-file finding requires cleanup while unrelated findings remain backlog.

#### Disabling a rule is not a resolution

Tags: rules, resolution.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L68)

- **Given** A finding requires cleanup in changed code.
- **When** Its rule is disabled or its source path is excluded.
- **Then** The finding is not recorded as fixed.

### Finding age

#### Moving a finding preserves its identity and age

Tags: identity, age.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L73)

- **Given** An inherited finding has a recorded identity and first-seen date.
- **When** Unrelated lines are inserted above it or the agent session restarts.
- **Then** Its identity and age remain unchanged and movement alone does not activate it.

#### Untouched debt escalates at its configured deadline

Tags: age, deadlines.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L78)

- **Given** An inherited finding has a project-configured deadline.
- **When** A check runs after that deadline.
- **Then** The finding escalates according to project policy without resetting its first-seen date.

### Runs on GitHub Actions

#### A workflow already red on GitHub is reported once

Tags: codex, ci, baseline.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L83)

- **Given** [A workflow failed on the upstream branch while another passed on the same commit](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L25).
- **When** [A session starts and tries to finish](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L50).
- **Then** [It is told the workflow, job and run address once, and may finish](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L62).

#### A run that fails on the session's own commit guards completion

Tags: codex, ci, completion.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L88)

- **Given** [The session has made a commit](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L39).
- **When** [A workflow fails on that commit and the session tries to finish](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L69).
- **Then** [Completion is refused, naming the workflow, job and run address, until the session commits a fix](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/ci_steps.py#L80).

## Each codebase's checks run once

### Shared daemon

#### Every client in a codebase shares one daemon

Tags: codex, daemon, clients.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L93)

- **Given** [An editor is connected to the daemon running the project's checks](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L54).
- **When** [A session starts in a directory inside the project](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L69).
- **Then** [The same daemon answers it with the latest result, and each check has started once](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L77).

#### Another worktree has a daemon of its own

Tags: codex, daemon, worktrees.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L98)

- **Given** [An editor is connected to the daemon running the project's checks](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L54).
- **When** [A session starts in another worktree of the repository](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L84).
- **Then** [The worktree's files are checked by a second daemon](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/sharing_steps.py#L92).

## Passing checks release the gates

### Release

#### Successful checks release the failure gate

Tags: codex, recovery.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L103)

- **Given** [A previously passing check now reports 29 warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L98).
- **When** [The repaired code passes its check](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L159).
- **Then** [Completion and configured publication actions are allowed](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/world.py#L166).

#### Passing checks release a queued correction

Tags: claude, completion, recovery.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L108)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The checks recover during the correction turn and the agent attempts publication](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Publication and completion succeed without another correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Multiple watchers

#### Gates follow each watcher's recovery

Tags: claude, completion, check-scope, recovery.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L113)

- **Given** [Zig and Zanity watchers both fail and publication requires only Zanity](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L245).
- **When** [Zanity recovers before Zig and the agent attempts publication and completion](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Publication follows Zanity while completion waits for both watchers to recover](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

## The agent is told once, not repeatedly

### Retry limits

#### Corrections stop when no work occurs

Tags: claude, completion, retry-loop.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L118)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turns repeatedly finish without using tools](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Only one correction is requested while completion and publication stay guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### Inspecting in a correction turn does not repeat the correction

Tags: claude, completion, retry-loop, inspection.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L123)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [Each correction turn reads files and runs the check, and the warnings do not change](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Only one correction is requested](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### Another process's changes give at most one correction

Tags: claude, completion, retry-loop, outside-changes.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L128)

- **Given** [A session whose checks are clean and which makes no edits](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L57).
- **When** [Another process changes files several times, so the check fails with a different count each time](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The session receives at most one correction, none says the failures came after its latest change, and completion stays guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Fresh corrections

#### A fresh correction follows when work resumes

Tags: claude, completion, repair.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L133)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [An empty correction remains guarded and the agent resumes inspection in a new turn](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L106).
- **Then** [Inspection succeeds and the remaining warnings request another correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### Changed findings give one fresh correction

Tags: claude, completion, new-findings.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L138)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [An empty correction remains guarded and the agent's next edit adds warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L151).
- **Then** [The new warnings request one fresh correction and empty retries remain guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### A recovered failure can request correction again

Tags: claude, completion, failure-cycle.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L143)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The failure is corrected and the same warnings return after another change](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The returning failure gets one fresh correction and empty retries remain guarded](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

## A stopped turn stays stopped until someone resumes it

### Interruption

#### An interrupted turn settles without a correction

Tags: claude, completion, interruption.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L148)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The agent turn is interrupted](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The turn settles without submitting a correction prompt](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### An interrupted correction stays stopped

Tags: claude, completion, interruption, retry-loop.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L153)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The correction turn is interrupted and the watcher repeats the same failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The interrupted turn settles without submitting another correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### API-error completion does not queue a correction

Tags: claude, completion, api-error, rate-limit.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L158)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The agent completes with the runtime's API-error event and the watcher repeats its failure](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The unsuccessful turn settles without requesting another correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### A user turn restores reporting after interruption

Tags: claude, completion, user-resume.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L163)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [The turn is interrupted and the user starts a new investigation turn](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [Inspection succeeds and the remaining failure requests a fresh correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

### Sessions

#### A restarted session resets correction suppression

Tags: claude, session, restart.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L168)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [A correction is interrupted and the session is ended and started again](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The new session reports its new failure and requests a fresh correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

#### A resumed session resets correction suppression

Tags: claude, session, resume.
[View test](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L173)

- **Given** [A previously passing watcher now reports warnings](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L19).
- **When** [A correction is interrupted and the agent resumes the session](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L34).
- **Then** [The resumed session reports its new failure and requests a fresh correction](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/claude_steps.py#L41).

## Projects choose how strict the gate is

### Modes and limits

#### Advisory mode reports failures without guarding

Tags: modes, advisory.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L178)

- **Given** The project runs overwatch in advisory mode.
- **And** A change introduces a new failure.
- **When** The agent tries to finish.
- **Then** Completion is allowed.
- **And** The agent is told of the new failure.

#### Strict mode waits for a result of the latest edit

Tags: modes, strict.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L185)

- **Given** The project runs overwatch in strict mode.
- **When** The agent edits and tries to finish before the checks have run on that edit.
- **Then** Completion is guarded until a result of the latest edit passes.

#### Edits wait while the agent is too far ahead of its checks

Tags: limits, max-ahead.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L190)

- **Given** The project allows the agent three edits ahead of its latest result.
- **And** Checks are still running on an earlier edit.
- **When** The agent attempts a fourth edit.
- **Then** The edit waits for a result.
- **And** Reading and running checks remain available.

#### Strict mode hands a lingering failure to a person

Tags: limits, red-budget.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L197)

- **Given** The project runs overwatch in strict mode with a budget of edits while red.
- **And** A new failure has been reported.
- **When** The agent spends its budget without clearing the failure.
- **Then** The turn stops and waits for a person instead of continuing.

#### A check that exceeds its time limit fails

Tags: limits, timeout.
[View proposal](https://github.com/benomahony/overwatch/blob/main/tests/acceptance/catalog.py#L203)

- **Given** The project sets a time limit on checks.
- **When** A run exceeds it.
- **Then** The run is stopped and reported to the agent as a timeout.
- **And** A timeout is never recorded as inherited backlog.

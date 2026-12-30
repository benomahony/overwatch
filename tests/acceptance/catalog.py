"""Behavior descriptions bind each implemented step to the real hook acceptance fixture."""
from .dsl import Scenario
from .world import AcceptanceWorld as World


SCENARIOS = (
    Scenario("Repair remains possible during failure", "A failure blocks finishing, not fixing", "Repair stays open", ("repair", "warnings"))
    .given("A previously passing check now reports 29 warnings", codex=World.new_warnings)
    .when("The agent lists, searches, reads, edits, and runs check commands", codex=World.inspect_and_repair)
    .then("Every repair operation is allowed and the edited file can be read", codex=World.repair_operations_allowed),

    Scenario("Inspection never starts a check", "A failure blocks finishing, not fixing", "Repair stays open", ("repair", "check-execution"))
    .given("A previously passing check now reports 29 warnings", codex=World.new_warnings)
    .and_("The checker is unavailable for a new run", codex=World.checker_cannot_run)
    .when("The agent lists files", codex=World.list_files)
    .then("Listing succeeds without rerunning or replacing the failed result", codex=World.inspection_did_not_run_checks),

    Scenario("Strict inherited-finding policy still permits inspection", "A failure blocks finishing, not fixing", "Repair stays open", ("baseline", "strict"))
    .given("Inherited findings are configured to block", codex=World.strict_inherited_policy)
    .and_("The session starts with 29 inherited warnings", codex=World.inherited_warnings)
    .when("The agent attempts completion, publication, and inspection", codex=World.attempt_completion_and_publication)
    .then("Completion and publication are denied while inspection remains available", codex=World.inherited_findings_guarded),

    Scenario("Protected actions stay protected on every attempt", "A failure blocks finishing, not fixing", "Protected actions", ("protected-actions",))
    .given("A previously passing check now reports 29 warnings", codex=World.new_warnings)
    .when("The agent attempts configured publication actions twice", codex=World.attempt_protected_actions)
    .then("Every attempt is denied with the failing check's summary", codex=World.protected_actions_denied),

    Scenario("Protected actions consult their relevant checks", "A failure blocks finishing, not fixing", "Protected actions", ("check-scope",))
    .given("Publication requires the passing Go check", codex=World.passing_go_required)
    .and_("The unrelated Zanity check develops 29 warnings", codex=World.new_warnings)
    .when("The agent attempts publication and completion", codex=World.attempt_completion_and_publication)
    .then("Publication is allowed while overall completion remains guarded", codex=World.publication_allowed_completion_guarded),

    Scenario("Denied publication does not restart corrections", "A failure blocks finishing, not fixing", "Protected actions", ("completion", "protected-actions"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("An empty correction remains guarded and publication is repeatedly denied", claude=World.claude_denied_tools)
    .then("Publication never executes and no further correction is submitted", claude=World.claude_denials_do_not_restart),

    Scenario("Completion stays guarded during a continuation", "A failure blocks finishing, not fixing", "Completion", ("completion",))
    .given("A previously passing check now reports 29 warnings", codex=World.new_warnings)
    .when("The agent repeatedly tries to finish, including a Stop continuation", codex=World.attempt_completion)
    .then("Every completion attempt remains guarded", codex=World.completion_denied),

    Scenario("Inherited debt does not absorb new failures", "Only new failures count", "Legacy debt", ("baseline", "regressions"))
    .given("The session starts with 29 inherited warnings under the default policy", codex=World.inherited_warnings)
    .when("The agent attempts completion and publication", codex=World.attempt_completion_and_publication)
    .then("Completion and configured publication actions are allowed", codex=World.inherited_findings_allowed)
    .when("A change increases the warning count to 30", codex=World.warnings_increase)
    .then("The new failure guards completion", codex=World.new_findings_guarded),

    Scenario("A commit made with a failing edit does not hide the failure", "Only new failures count", "Legacy debt", ("baseline", "regressions", "commits"))
    .given("The project's files are committed and the session starts with a passing check", codex=World.committed_clean_session)
    .when("One shell step breaks the check and commits the change", codex=World.break_and_commit_in_one_step)
    .then("The failure is reported as new and Stop is refused", codex=World.commit_does_not_hide_failure),

    Scenario("Editing a function activates its inherited findings", "Only new failures count", "Changed-code cleanup", ("changed-code",), status="proposed")
    .given("A function has three inherited warnings and another function has twelve")
    .when("The agent changes the first function")
    .then("Its three warnings require cleanup while the other twelve remain backlog")
    .and_("Repair tools remain available while completion is guarded"),

    Scenario("Changed code activates the cross-file findings it participates in", "Only new failures count", "Changed-code cleanup", ("changed-code", "cross-file"), status="proposed")
    .given("An inherited finding involves functions in two files")
    .when("The agent changes one of those participating functions")
    .then("That cross-file finding requires cleanup while unrelated findings remain backlog"),

    Scenario("Disabling a rule is not a resolution", "Only new failures count", "Changed-code cleanup", ("rules", "resolution"), status="proposed")
    .given("A finding requires cleanup in changed code")
    .when("Its rule is disabled or its source path is excluded")
    .then("The finding is not recorded as fixed"),

    Scenario("Moving a finding preserves its identity and age", "Only new failures count", "Finding age", ("identity", "age"), status="proposed")
    .given("An inherited finding has a recorded identity and first-seen date")
    .when("Unrelated lines are inserted above it or the agent session restarts")
    .then("Its identity and age remain unchanged and movement alone does not activate it"),

    Scenario("Untouched debt escalates at its configured deadline", "Only new failures count", "Finding age", ("age", "deadlines"), status="proposed")
    .given("An inherited finding has a project-configured deadline")
    .when("A check runs after that deadline")
    .then("The finding escalates according to project policy without resetting its first-seen date"),

    Scenario("A workflow already red on GitHub is reported once", "Only new failures count", "Runs on GitHub Actions", ("ci", "baseline"))
    .given("A workflow failed on the upstream branch while another passed on the same commit", codex=World.ci_already_red)
    .when("A session starts and tries to finish", codex=World.ci_session_runs)
    .then("It is told the workflow, job and run address once, and may finish", codex=World.ci_told_once_unguarded),

    Scenario("A run that fails on the session's own commit guards completion", "Only new failures count", "Runs on GitHub Actions", ("ci", "completion"))
    .given("The session has made a commit", codex=World.ci_session_commits)
    .when("A workflow fails on that commit and the session tries to finish", codex=World.ci_run_fails)
    .then("Completion is refused, naming the workflow, job and run address, until the session commits a fix", codex=World.ci_failure_guards),

    Scenario("Every client in a codebase shares one daemon", "Each codebase's checks run once", "Shared daemon", ("daemon", "clients"))
    .given("An editor is connected to the daemon running the project's checks", codex=World.sharing_client)
    .when("A session starts in a directory inside the project", codex=World.sharing_joins)
    .then("The same daemon answers it with the latest result, and each check has started once", codex=World.sharing_same_daemon),

    Scenario("Another worktree has a daemon of its own", "Each codebase's checks run once", "Shared daemon", ("daemon", "worktrees"))
    .given("An editor is connected to the daemon running the project's checks", codex=World.sharing_client)
    .when("A session starts in another worktree of the repository", codex=World.sharing_joins_worktree)
    .then("The worktree's files are checked by a second daemon", codex=World.sharing_own_daemon),

    Scenario("Successful checks release the failure gate", "Passing checks release the gates", "Release", ("recovery",))
    .given("A previously passing check now reports 29 warnings", codex=World.new_warnings)
    .when("The repaired code passes its check", codex=World.report_success)
    .then("Completion and configured publication actions are allowed", codex=World.gates_cleared),

    Scenario("Passing checks release a queued correction", "Passing checks release the gates", "Release", ("completion", "recovery"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The checks recover during the correction turn and the agent attempts publication", claude=World.claude_checks_recover)
    .then("Publication and completion succeed without another correction", claude=World.claude_recovery_releases_gate),

    Scenario("Gates follow each watcher's recovery", "Passing checks release the gates", "Multiple watchers", ("completion", "check-scope", "recovery"))
    .given("Zig and Zanity watchers both fail and publication requires only Zanity", claude=World.claude_two_watchers)
    .when("Zanity recovers before Zig and the agent attempts publication and completion", claude=World.claude_mixed_recovery)
    .then("Publication follows Zanity while completion waits for both watchers to recover", claude=World.claude_mixed_gates_follow_reports),

    Scenario("Corrections stop when no work occurs", "The agent is told once, not repeatedly", "Retry limits", ("completion", "retry-loop"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The correction turns repeatedly finish without using tools", claude=World.claude_empty_corrections)
    .then("Only one correction is requested while completion and publication stay guarded", claude=World.claude_loop_stops),

    Scenario("Inspecting in a correction turn does not repeat the correction", "The agent is told once, not repeatedly", "Retry limits", ("completion", "retry-loop", "inspection"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("Each correction turn reads files and runs the check, and the warnings do not change", claude=World.claude_inspecting_corrections)
    .then("Only one correction is requested", claude=World.claude_inspection_does_not_repeat),

    Scenario("Another process's changes give at most one correction", "The agent is told once, not repeatedly", "Retry limits", ("completion", "retry-loop", "outside-changes"))
    .given("A session whose checks are clean and which makes no edits", claude=World.claude_clean_session)
    .when("Another process changes files several times, so the check fails with a different count each time", claude=World.claude_outside_changes)
    .then("The session receives at most one correction, none says the failures came after its latest change, and completion stays guarded", claude=World.claude_outside_changes_correct_once),

    Scenario("A fresh correction follows when work resumes", "The agent is told once, not repeatedly", "Fresh corrections", ("completion", "repair"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("An empty correction remains guarded and the agent resumes inspection in a new turn", claude=World.claude_work_resumes)
    .then("Inspection succeeds and the remaining warnings request another correction", claude=World.claude_correction_resumes),

    Scenario("Changed findings give one fresh correction", "The agent is told once, not repeatedly", "Fresh corrections", ("completion", "new-findings"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("An empty correction remains guarded and the agent's next edit adds warnings", claude=World.claude_findings_change)
    .then("The new warnings request one fresh correction and empty retries remain guarded", claude=World.claude_changed_findings_get_one_correction),

    Scenario("A recovered failure can request correction again", "The agent is told once, not repeatedly", "Fresh corrections", ("completion", "failure-cycle"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The failure is corrected and the same warnings return after another change", claude=World.claude_repeat_failure_cycle)
    .then("The returning failure gets one fresh correction and empty retries remain guarded", claude=World.claude_repeat_failure_is_fresh),

    Scenario("An interrupted turn settles without a correction", "A stopped turn stays stopped until someone resumes it", "Interruption", ("completion", "interruption"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The agent turn is interrupted", claude=World.claude_abort)
    .then("The turn settles without submitting a correction prompt", claude=World.claude_abort_settles),

    Scenario("An interrupted correction stays stopped", "A stopped turn stays stopped until someone resumes it", "Interruption", ("completion", "interruption", "retry-loop"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The correction turn is interrupted and the watcher repeats the same failure", claude=World.claude_abort_correction)
    .then("The interrupted turn settles without submitting another correction", claude=World.claude_interrupted_correction_stays_stopped),

    Scenario("API-error completion does not queue a correction", "A stopped turn stays stopped until someone resumes it", "Interruption", ("completion", "api-error", "rate-limit"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The agent completes with the runtime's API-error event and the watcher repeats its failure", claude=World.claude_api_error)
    .then("The unsuccessful turn settles without requesting another correction", claude=World.claude_api_error_settles),

    Scenario("A user turn restores reporting after interruption", "A stopped turn stays stopped until someone resumes it", "Interruption", ("completion", "user-resume"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("The turn is interrupted and the user starts a new investigation turn", claude=World.claude_resume_after_interruption)
    .then("Inspection succeeds and the remaining failure requests a fresh correction", claude=World.claude_user_resume_reports_again),

    Scenario("A restarted session resets correction suppression", "A stopped turn stays stopped until someone resumes it", "Sessions", ("session", "restart"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("A correction is interrupted and the session is ended and started again", claude=World.claude_restart_session)
    .then("The new session reports its new failure and requests a fresh correction", claude=World.claude_restarted_session_corrects),

    Scenario("A resumed session resets correction suppression", "A stopped turn stays stopped until someone resumes it", "Sessions", ("session", "resume"))
    .given("A previously passing watcher now reports warnings", claude=World.claude_new_failure)
    .when("A correction is interrupted and the agent resumes the session", claude=World.claude_resume_session)
    .then("The resumed session reports its new failure and requests a fresh correction", claude=World.claude_resumed_session_corrects),

    Scenario("Advisory mode reports failures without guarding", "Projects choose how strict the gate is", "Modes and limits", ("modes", "advisory"), status="proposed")
    .given("The project runs overwatch in advisory mode")
    .and_("A change introduces a new failure")
    .when("The agent tries to finish")
    .then("Completion is allowed")
    .and_("The agent is told of the new failure"),

    Scenario("Strict mode waits for a result of the latest edit", "Projects choose how strict the gate is", "Modes and limits", ("modes", "strict"), status="proposed")
    .given("The project runs overwatch in strict mode")
    .when("The agent edits and tries to finish before the checks have run on that edit")
    .then("Completion is guarded until a result of the latest edit passes"),

    Scenario("Edits wait while the agent is too far ahead of its checks", "Projects choose how strict the gate is", "Modes and limits", ("limits", "max-ahead"), status="proposed")
    .given("The project allows the agent three edits ahead of its latest result")
    .and_("Checks are still running on an earlier edit")
    .when("The agent attempts a fourth edit")
    .then("The edit waits for a result")
    .and_("Reading and running checks remain available"),

    Scenario("Strict mode hands a lingering failure to a person", "Projects choose how strict the gate is", "Modes and limits", ("limits", "red-budget"), status="proposed")
    .given("The project runs overwatch in strict mode with a budget of edits while red")
    .and_("A new failure has been reported")
    .when("The agent spends its budget without clearing the failure")
    .then("The turn stops and waits for a person instead of continuing"),

    Scenario("A check that exceeds its time limit fails", "Projects choose how strict the gate is", "Modes and limits", ("limits", "timeout"), status="proposed")
    .given("The project sets a time limit on checks")
    .when("A run exceeds it")
    .then("The run is stopped and reported to the agent as a timeout")
    .and_("A timeout is never recorded as inherited backlog"),
)

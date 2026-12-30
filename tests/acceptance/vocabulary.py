"""The words implemented scenarios describe states and actions in, each tied to the names in spec/*.tla it stands for.

A Given or Then step states facts joined by "and"; a When step takes actions joined by ", then". An empty tuple marks
a fact or action the specification does not model."""

STATES: dict[str, tuple[str, ...]] = {
    "a check reports a new failure": ("NewFailure",),
    "two checks report new failures": ("NewFailure",),
    "the check reports only inherited findings": ("baseline", "NewFailure"),
    "the check passes": ("reports",),
    "the inherited policy is block": ("inherited",),
    "publication selects a passing check": ("selected", "SelectedChecks"),
    "publication selects one of them": ("selected", "SelectedChecks"),
    "the project is committed": ("head",),
    "the agent is told once that the findings are back": ("Back", "EachReturnIsToldOnce"),
    "the checker cannot start a new run": (),
    "inspection is allowed": ("InspectionAlwaysAllowed",),
    "repair is allowed": ("InspectionAlwaysAllowed",),
    "no check starts": ("InspectionIndependentOfChecks", "busy"),
    "publication is denied": ("Decision", "Guarded"),
    "publication is allowed": ("Decision", "Guarded"),
    "the denial names the failure": (),
    "completion is guarded": ("Guard", "CompletionUsesHostCapability"),
    "completion is allowed": ("Guard",),
    "publication follows the selected check": ("Guarded", "SelectedChecks"),
    "completion follows every check": ("Guard",),
    "the failure is reported as new": ("Told",),
    "the failure is attributed to another process": ("outside",),
    "no correction is queued": ("corrections",),
    "one correction is queued": ("corrections", "CorrectionRequestsAreDeduplicated"),
    "a second correction is queued": ("corrections", "CorrectionRequestsAreDeduplicated"),
    "the turn ends": ("inTurn", "EndsTurn"),
    "a workflow failed on the upstream branch": ("Failing",),
    "another passed on the same commit": ("run",),
    "the session is told once of the failed workflow's job with its run address": ("told", "EachFailureIsToldOnce"),
    "the session has made a commit": ("Made",),
    "the denial names the failed workflow's job with its run address": ("told",),
    "completion is allowed once the session commits a fix": ("MayFinish", "CommittingAgainReleases"),
    "an editor is connected to the project's daemon": ("Answer",),
    "the session joins that daemon": ("Answer", "OneDaemonPerWorktree"),
    "each check has started once": ("ChecksRunUnderTheLock",),
    "the worktree has a daemon of its own": ("OneDaemonPerWorktree",),
}

ACTIONS: dict[str, tuple[str, ...]] = {
    "the agent requests inspection": ("Request", "Respond"),
    "the agent requests inspection and repair": ("Request", "Respond"),
    "the agent requests publication twice": ("Request", "Respond"),
    "the agent requests publication": ("Request", "Respond"),
    "the agent requests publication repeatedly": ("Request", "Respond"),
    "the agent requests completion repeatedly": ("Request", "Respond"),
    "the agent requests completion, publication and inspection": ("Request", "Respond"),
    "a check finishes passing": ("FinishCheck",),
    "the fix is reverted": ("Read", "Remaining"),
    "a check finishes with another new failure": ("FinishCheck",),
    "a check finishes with changed findings": ("FinishCheck",),
    "a check finishes with the same failure": ("FinishCheck",),
    "the selected check finishes passing": ("FinishCheck",),
    "the other check finishes passing": ("FinishCheck",),
    "another process's changes finish checks with different findings": ("OutsideFinish",),
    "one tool call brings a new failure and commits it": ("FinishCheck", "HeadMoves"),
    "the correction turn starts": ("StartCorrectionTurn",),
    "each correction turn ends without tool work": ("StartCorrectionTurn", "Respond"),
    "each correction turn inspects without changing the findings": ("StartCorrectionTurn", "WorkCompleted"),
    "the person's next turn completes tool work": ("StartTurn", "WorkCompleted"),
    "the turn is interrupted": (),
    "the correction turn is interrupted": (),
    "the turn ends with an API error": (),
    "the session stops": ("Stop",),
    "the session restarts": ("Restart",),
    "the session resumes": ("Restart",),
    "the agent requests completion": ("Request", "Respond"),
    "a session starts": ("Read",),
    "a workflow fails on that commit": ("RunEnds",),
    "a session starts in a directory inside the project": ("Ask",),
    "a session starts in another worktree of the repository": ("Ask",),
}


def lowered(text: str) -> str:
    """text with its first letter lower case, as a fact reads inside a sentence."""
    return text[:1].lower() + text[1:]


def state_facts(text: str) -> tuple[str, ...]:
    """The facts a Given or Then step's text states, in the order it states them."""
    return tuple(lowered(fact) for fact in text.split(" and ") if fact)


def action_facts(text: str) -> tuple[str, ...]:
    """The actions a When step's text takes, in the order it takes them."""
    return tuple(lowered(action) for action in text.split(", then ") if action)

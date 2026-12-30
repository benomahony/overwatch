---------------------------- MODULE Ratchet ----------------------------
(* Section: Imports

Shared operators used by this module are imported below.
*)
EXTENDS Naturals, FiniteSets, FailurePolicy

(* Section: Inherited failures that come back

A session's baseline is what its check failed with before the session changed
anything, and it stays as it was: Overwatch.tla models it. An inherited
failure that was fixed can therefore come back without being a new one. That
must not hold completion, since a fix that makes something else worse is
rightly reverted, but the agent may have undone the fix without meaning to.
So it is told, once for each such failure, and nothing is refused. This
module models what one session makes of its inherited failures.
*)
CONSTANT Names
ASSUME "timeout" \notin Names

Results == SUBSET Names
Unfinished == {"timeout"}

(* Section: State shape

baseline is the inherited failures and report the latest result. fixed are the
inherited failures that some finished result did not hold, and told those the
agent has heard came back. tellings counts how often each was told, for the
properties alone.
*)
VARIABLES baseline, report, fixed, told, tellings

vars == <<baseline, report, fixed, told, tellings>>

TypeOK ==
    /\ baseline \in Results
    /\ report \in Results \cup {Unfinished}
    /\ fixed \subseteq baseline /\ told \subseteq fixed
    /\ tellings \in [Names -> 0..2]

(* Section: Initial state

The first result is the baseline, so nothing has been fixed yet. Remaining is
what is left of the baseline: the inherited failures no result showed fixed.
*)
Init ==
    /\ baseline \in Results /\ report = baseline
    /\ fixed = {} /\ told = {}
    /\ tellings = [n \in Names |-> 0]

Remaining == baseline \ fixed

(* Section: Reads

A result holds any failures, or is unfinished when the check timed out or
could not run: it then shows nothing fixed and nothing back. heard says
whether this read's output reaches the agent: when it does not, nothing
counts as told, so a later read tells it. The commit moving under the session
takes the next result as a new baseline and starts afresh.
*)
Back(result) == IF result = Unfinished THEN {} ELSE fixed \cap result

Read(result, heard) ==
    LET fresh == IF heard THEN Back(result) \ told ELSE {}
    IN
    /\ report' = result
    /\ fixed' = IF result = Unfinished THEN fixed ELSE fixed \cup (baseline \ result)
    /\ told' = told \cup fresh
    /\ tellings' = [n \in Names |-> tellings[n] + IF n \in fresh THEN 1 ELSE 0]
    /\ UNCHANGED baseline

HeadMoves(result) ==
    /\ baseline' = result /\ report' = result
    /\ fixed' = {} /\ told' = {}
    /\ tellings' = [n \in Names |-> 0]

(* Section: Allowed executions and fairness

Any result can follow any other. Weak fairness says the session keeps reading
its check with its agent listening, without imposing deadlines.
*)
Next ==
    \/ \E result \in Results \cup {Unfinished}, heard \in BOOLEAN : Read(result, heard)
    \/ \E result \in Results : HeadMoves(result)

Reread == Read(report, TRUE)

Spec == Init /\ [][Next]_vars /\ WF_vars(Reread)

(* Section: Safety and progress properties

What remains of a session's inherited failures only ever shrinks: that is the
ratchet, and it is soft, as crossing back over it is told and not refused.
Guard is the decision on completion, under the policy that lets inherited
failures be. One that comes back never holds it. None is told twice, none is
told that no result had shown fixed, and an unfinished result tells nothing.
One that is back and stays is eventually told.
*)
Guard == FailureGuards(report, baseline, "allow")

ReturnsNeverGuard == report \subseteq baseline => ~Guard
EachReturnIsToldOnce == \A n \in Names : tellings[n] <= 1

RemainingOnlyShrinks ==
    [][(\E result \in Results \cup {Unfinished}, heard \in BOOLEAN : Read(result, heard))
        => Remaining' \subseteq Remaining]_vars
OnlyReturnsAreTold ==
    [][\A n \in Names : tellings'[n] > tellings[n] => n \in fixed /\ n \in report']_vars
UnfinishedResultsSayNothing ==
    [][report' = Unfinished => fixed' = fixed /\ told' = told]_vars
LastingReturnsAreTold ==
    \A n \in Names : <>[](n \in Back(report)) => <>(n \in told)
=============================================================================

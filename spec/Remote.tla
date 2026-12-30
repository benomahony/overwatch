---------------------------- MODULE Remote ----------------------------
(* Section: Imports

Shared operators used by this module are imported below.
*)
EXTENDS Naturals, Sequences, FiniteSets

(* Section: Runs of commits already sent to a remote

A checker with a remote, such as the one that follows GitHub Actions, reports
the latest completed run of each workflow. Its failures belong to a commit
and not to the files as they are, so no edit causes or clears one, and none
enters the session's baseline. Failures are told once each, and hold
completion only on a commit the session made. This module models what one
session makes of those runs. Overwatch.tla models checks of the files.
*)
CONSTANTS Workflows, MaxCommits

CommitIds == 1..MaxCommits
Failures == [commit : CommitIds, workflow : Workflows]

(* Section: State shape

maker says who made each commit, in order: the session, or anyone else whose
commits a pull brings in. sent is how many of them the remote has. run is the
latest completed run of each workflow, on commit 0 before its first. head is
the last commit the session has read. commits are those of its own it knows
of, told the failures its agent has heard, answered those it has committed
again after hearing, and guarding those that hold its completion. tellings
counts how often each failure was told, for the properties alone.
*)
VARIABLES maker, sent, run, head, commits, told, answered, guarding, tellings

vars == <<maker, sent, run, head, commits, told, answered, guarding, tellings>>

TypeOK ==
    /\ maker \in Seq({"session", "other"}) /\ Len(maker) <= MaxCommits
    /\ sent \in 0..Len(maker) /\ head \in 0..Len(maker)
    /\ run \in [Workflows -> [commit : 0..MaxCommits, failed : BOOLEAN]]
    /\ commits \subseteq CommitIds
    /\ told \subseteq Failures /\ answered \subseteq Failures
    /\ guarding \subseteq Failures
    /\ tellings \in [Failures -> 0..2]

(* Section: Initial state

The session starts on a commit someone else made and sent, on which each
workflow may have failed already.
*)
Init ==
    /\ maker = <<"other">> /\ sent = 1 /\ head = 1
    /\ run \in [Workflows ->
           {[commit |-> 0, failed |-> FALSE], [commit |-> 1, failed |-> TRUE]}]
    /\ commits = {} /\ told = {} /\ answered = {} /\ guarding = {}
    /\ tellings = [f \in Failures |-> 0]

(* Section: Commits and runs

A person decides when commits are sent. A run ends on any commit the remote
has that is no older than the last run's, and running the same commit again
may change its verdict.
*)
Commit(who) ==
    /\ Len(maker) < MaxCommits /\ maker' = Append(maker, who)
    /\ UNCHANGED <<sent, run, head, commits, told, answered, guarding, tellings>>

Send ==
    /\ sent < Len(maker) /\ sent' = Len(maker)
    /\ UNCHANGED <<maker, run, head, commits, told, answered, guarding, tellings>>

RunEnds(w) ==
    /\ \E c \in CommitIds, failed \in BOOLEAN :
        /\ run[w].commit <= c /\ c <= sent
        /\ run' = [run EXCEPT ![w] = [commit |-> c, failed |-> failed]]
    /\ UNCHANGED <<maker, sent, head, commits, told, answered, guarding, tellings>>

(* Section: Reads

Failing holds a failure for each workflow whose latest run failed. When the
runs cannot be read, a read finds none, so it guards nothing. A read learns
which commits since its last the session made. Such a commit answers every
failure the agent had been told of, since nothing here can show that a fix
works before it is sent; holding on for that would leave the agent no way to
finish. One it had not been told of still guards. heard says whether this
read's output reaches the agent: when it does not, nothing counts as told.
*)
Failing == {f \in Failures : run[f.workflow] = [commit |-> f.commit, failed |-> TRUE]}
Made == {c \in (head + 1)..Len(maker) : maker[c] = "session"}

Read(heard, readable) ==
    LET failures == IF readable THEN Failing ELSE {}
        fresh == IF heard THEN failures \ told ELSE {}
    IN
    /\ head' = Len(maker) /\ commits' = commits \cup Made
    /\ answered' = answered \cup (IF Made # {} THEN guarding \cap told ELSE {})
    /\ guarding' = {f \in failures : f.commit \in commits' /\ f \notin answered'}
    /\ told' = told \cup fresh
    /\ tellings' = [f \in Failures |-> tellings[f] + IF f \in fresh THEN 1 ELSE 0]
    /\ UNCHANGED <<maker, sent, run>>

(* Section: Allowed executions and fairness

Commits, sends and runs may stop at any time. Weak fairness says the session
keeps reading the runs with its agent listening, without imposing deadlines.
*)
Next ==
    \/ \E who \in {"session", "other"} : Commit(who)
    \/ Send
    \/ \E w \in Workflows : RunEnds(w)
    \/ \E heard, readable \in BOOLEAN : Read(heard, readable)

Spec == Init /\ [][Next]_vars /\ WF_vars(Read(TRUE, TRUE))

(* Section: Safety and progress properties

MayFinish is the decision on completion. Only a failure on a commit the
session made ever holds it, so a branch that was red before the session, or
that someone else broke, never does. No failure is told twice. A session told
of every failure that holds it can always finish by committing again, while a
commit made before the agent heard of a failure answers nothing. A failure
that lasts is eventually told.
*)
MayFinish == guarding = {}

OnlyOwnCommitsGuard == \A f \in guarding : maker[f.commit] = "session"
EachFailureIsToldOnce == \A f \in Failures : tellings[f] <= 1
AnsweredFailuresWereTold == answered \subseteq told

CommittingAgainReleases ==
    [][(\E heard, readable \in BOOLEAN : Read(heard, readable)) /\ Made # {}
        => guarding' \cap (guarding \cap told) = {}]_vars
UnheardFailuresKeepGuarding ==
    [][(\E heard \in BOOLEAN : Read(heard, TRUE))
        => (guarding \ told) \cap Failing \subseteq guarding']_vars
LastingFailuresAreTold ==
    \A f \in Failures : <>[](f \in Failing) => <>(f \in told)
=============================================================================

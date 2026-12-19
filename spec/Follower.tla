---------------------------- MODULE Follower ----------------------------
(* Section: Imports

Shared operators used by this module are imported below.
*)
EXTENDS Naturals

(* Section: Checks the daemon runs and checks only hooks run

The daemon runs each check that has a watch command and publishes its results
unasked; a follower reads each publication for the session, as a hook would.
A suite, a check with no watch command, runs only when a hook reads the session
and finds the workspace changed since the version the session saved as checked.
That saved version is one value for every check, so a read must not save a
version that a check it reports has not run on. This module models that saved
version with one check of each kind; Overwatch.tla models a single check's
runs, results and notifications in full.
*)
CONSTANTS MaxEdits

Versions == 0..MaxEdits

(* Section: State shape

head is the workspace version. published is the version the watch command
last built and published; unread says the follower has yet to read it. suite
is the version the suite's saved report was run on, and checked the version
the session saved as checked, the workspace fingerprint a hook compares.
*)
VARIABLES head, published, unread, suite, checked

vars == <<head, published, unread, suite, checked>>

TypeOK ==
    /\ head \in Versions
    /\ published \in 0..head /\ unread \in BOOLEAN
    /\ suite \in 0..head /\ checked \in 0..head

(* Section: Initial state

The session has read once: both checks ran on the first version, and the
session saved it as checked.
*)
Init ==
    /\ head = 0 /\ published = 0 /\ unread = FALSE
    /\ suite = 0 /\ checked = 0

(* Section: The workspace and the daemon

An edit, the agent's or another process's, advances the workspace. The watch
command builds the workspace as it is and publishes the result.
*)
Edit ==
    /\ head < MaxEdits /\ head' = head + 1
    /\ UNCHANGED <<published, unread, suite, checked>>

Publish ==
    /\ published # head /\ published' = head /\ unread' = TRUE
    /\ UNCHANGED <<head, suite, checked>>

(* Section: Reads

A hook read that finds the workspace changed since the saved version runs the
suite on it and saves that version; one that finds it unchanged reuses the
saved reports and changes nothing. A follower read takes the watch command's
publication and carries the suite's saved report over, as the suite did not
run, so it keeps the saved version: saving the workspace's version instead
would tell every later hook read that the suite had already run on it.
*)
HookRead ==
    /\ checked # head
    /\ suite' = head /\ checked' = head
    /\ UNCHANGED <<head, published, unread>>

Follow ==
    /\ unread /\ unread' = FALSE
    /\ UNCHANGED <<head, published, suite, checked>>

(* Section: Allowed executions and fairness

Once the edits stop and every check and read has caught up, the session idles;
Idle is enabled only then, so any other state with nothing to do is a
deadlock TLC reports. Hooks keep reading while the agent works, the watch
command keeps building, and the follower keeps reading what it publishes.
Weak fairness says each does so eventually, without imposing deadlines.
*)
Idle ==
    /\ head = MaxEdits /\ published = head /\ ~unread /\ checked = head
    /\ UNCHANGED vars

Next == Edit \/ Publish \/ HookRead \/ Follow \/ Idle

Spec ==
    /\ Init /\ [][Next]_vars
    /\ WF_vars(HookRead) /\ WF_vars(Publish) /\ WF_vars(Follow)

(* Section: Safety and progress properties

The saved version is always one the suite ran on, so no read marks the
workspace checked for a suite that has not seen it. Under Spec fairness, the
suite runs on the workspace as it ends up, however the follower's reads and
the hooks' reads interleave.
*)
SavedVersionWasChecked == checked = suite
EveryEditIsChecked == <>[](suite = head)
=============================================================================

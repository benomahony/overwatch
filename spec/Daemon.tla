---------------------------- MODULE Daemon ----------------------------
(* Section: Imports

Shared operators used by this module are imported below.
*)
EXTENDS Naturals, FiniteSets

(* Section: One daemon for each worktree

Every host's adapter is a client of one daemon, which runs the worktree's
checks. A client finds it by the worktree alone: a socket to ask on and a
lock naming the process that serves there. The host is no part of that
address, nor is any directory it offers its plugins, so an editor and every
agent in a worktree meet at the same daemon, and each check runs once.
Another worktree holds other files, so it has a daemon of its own.

The other modules take that daemon as given. This one models how clients of
different releases find, start, replace and lose it.
*)
CONSTANTS Clients, Daemons, Worktrees, Releases, MaxAsks, MaxCrashes

None == "none"

(* Section: State shape

worktree and release are each client's, and never change. phase says whether
a client is idle, asking, or replacing the outdated daemon named in target.
own is the daemon it started for this ask. daemon gives each process its
worktree, release and state. holder is the process holding a worktree's lock,
a daemon for as long as it lives, and socket is the daemon that last listened
there, which a killed one leaves behind. asks and crashes bound the model.
*)
VARIABLES worktree, release, phase, target, own, daemon, holder, socket,
          asks, crashes

vars == <<worktree, release, phase, target, own, daemon, holder, socket,
          asks, crashes>>

TypeOK ==
    /\ worktree \in [Clients -> Worktrees]
    /\ release \in [Clients -> Releases]
    /\ phase \in [Clients -> {"idle", "asking", "replacing"}]
    /\ target \in [Clients -> Daemons \cup {None}]
    /\ own \in [Clients -> Daemons \cup {None}]
    /\ daemon \in [Daemons ->
           [worktree : Worktrees, release : Releases,
            state : {"starting", "serving", "stopping", "exited"}]]
    /\ holder \in [Worktrees -> Daemons \cup Clients \cup {None}]
    /\ socket \in [Worktrees -> Daemons \cup {None}]
    /\ asks \in [Clients -> 0..MaxAsks]
    /\ crashes \in 0..MaxCrashes

(* Section: Initial state

No daemon runs. Clients may share a worktree or not, and may come from
different releases, as hosts update their plugins separately.
*)
Init ==
    /\ worktree \in [Clients -> Worktrees]
    /\ release \in [Clients -> Releases]
    /\ phase = [c \in Clients |-> "idle"]
    /\ target = [c \in Clients |-> None]
    /\ own = [c \in Clients |-> None]
    /\ daemon \in [Daemons ->
           [worktree : {CHOOSE w \in Worktrees : TRUE},
            release : {CHOOSE r \in Releases : TRUE}, state : {"exited"}]]
    /\ holder = [w \in Worktrees |-> None]
    /\ socket = [w \in Worktrees |-> None]
    /\ asks = [c \in Clients |-> 0]
    /\ crashes = 0

(* Section: Processes

A process identifier is free for a new daemon once its last one exited and
nothing still refers to it.
*)
State(d) == IF d = None THEN "exited" ELSE daemon[d].state
Answers(w) == State(socket[w]) = "serving"
IsFree(d) ==
    /\ daemon[d].state = "exited"
    /\ \A c \in Clients : own[c] # d /\ target[c] # d
    /\ \A w \in Worktrees : socket[w] # d
SetState(d, state) == daemon' = [daemon EXCEPT ![d].state = state]

(* Section: Asking

A client that finds no daemon answering starts one of its own release, and
keeps trying the socket. The daemon it started exits when another process
holds the lock: another client's daemon, or one still stopping. The client
then starts another, or a daemon that was stopping as it asked would leave
it waiting for an answer that never comes.
*)
Ask(c) ==
    /\ phase[c] = "idle" /\ asks[c] < MaxAsks
    /\ phase' = [phase EXCEPT ![c] = "asking"]
    /\ asks' = [asks EXCEPT ![c] = @ + 1]
    /\ UNCHANGED <<worktree, release, target, own, daemon, holder, socket,
                   crashes>>

Start(c) ==
    /\ phase[c] = "asking" /\ ~Answers(worktree[c])
    /\ State(own[c]) = "exited"
    /\ \E d \in Daemons :
        /\ IsFree(d)
        /\ daemon' = [daemon EXCEPT ![d] =
               [worktree |-> worktree[c], release |-> release[c],
                state |-> "starting"]]
        /\ own' = [own EXCEPT ![c] = d]
    /\ UNCHANGED <<worktree, release, phase, target, holder, socket, asks,
                   crashes>>

(* Section: Answers and older releases

A daemon at least as new as the client is kept. An older one's answer stands,
as it may already have acted on the event, and the client then replaces it
before asking anything else. Its next ask may still find an older daemon that
an older client has started since: were it to keep replacing those until one
of its own release answered, the two clients could take turns for good.
*)
Answer(c) ==
    LET d == socket[worktree[c]] IN
    /\ phase[c] = "asking" /\ Answers(worktree[c])
    /\ IF daemon[d].release >= release[c]
       THEN /\ phase' = [phase EXCEPT ![c] = "idle"]
            /\ UNCHANGED target
       ELSE /\ phase' = [phase EXCEPT ![c] = "replacing"]
            /\ target' = [target EXCEPT ![c] = d]
    /\ own' = [own EXCEPT ![c] = None]
    /\ UNCHANGED <<worktree, release, daemon, holder, socket, asks, crashes>>

(* Section: Replacing an outdated daemon

Several clients may find the same daemon outdated. Each stops only the
process that answered it, never whichever holds the lock by then, which may
be the replacement another client has started. With the lock free, the client
holds it for a moment to remove a socket left behind.
*)
Signal(c) ==
    /\ phase[c] = "replacing" /\ holder[worktree[c]] = target[c]
    /\ State(target[c]) = "serving" /\ SetState(target[c], "stopping")
    /\ UNCHANGED <<worktree, release, phase, target, own, holder, socket,
                   asks, crashes>>

TakeOver(c) ==
    /\ phase[c] = "replacing" /\ holder[worktree[c]] = None
    /\ holder' = [holder EXCEPT ![worktree[c]] = c]
    /\ UNCHANGED <<worktree, release, phase, target, own, daemon, socket,
                   asks, crashes>>

Replaced(c) ==
    LET w == worktree[c] IN
    /\ phase[c] = "replacing" /\ holder[w] \notin {None, target[c]}
    /\ IF holder[w] = c
       THEN /\ holder' = [holder EXCEPT ![w] = None]
            /\ socket' = [socket EXCEPT ![w] = None]
       ELSE UNCHANGED <<holder, socket>>
    /\ phase' = [phase EXCEPT ![c] = "idle"]
    /\ target' = [target EXCEPT ![c] = None]
    /\ UNCHANGED <<worktree, release, own, daemon, asks, crashes>>

(* Section: The daemon's life

A daemon serves only once it holds its worktree's lock, and otherwise exits
having started no check. It stops when no client has asked for a while, which
is far longer than an asking client takes to reach it. Stopping, it answers
no one, ends its checks, then removes its socket and lets go of the lock. A
killed daemon loses the lock with its process but leaves its socket.
*)
Settle(d) ==
    LET w == daemon[d].worktree IN
    /\ daemon[d].state = "starting"
    /\ IF holder[w] = None
       THEN /\ holder' = [holder EXCEPT ![w] = d]
            /\ socket' = [socket EXCEPT ![w] = d]
            /\ SetState(d, "serving")
       ELSE SetState(d, "exited") /\ UNCHANGED <<holder, socket>>
    /\ UNCHANGED <<worktree, release, phase, target, own, asks, crashes>>

RunOut(d) ==
    /\ daemon[d].state = "serving"
    /\ \A c \in Clients :
        phase[c] = "asking" => worktree[c] # daemon[d].worktree
    /\ SetState(d, "stopping")
    /\ UNCHANGED <<worktree, release, phase, target, own, holder, socket,
                   asks, crashes>>

Exit(d) ==
    LET w == daemon[d].worktree IN
    /\ daemon[d].state = "stopping" /\ SetState(d, "exited")
    /\ holder' = [holder EXCEPT ![w] = None]
    /\ socket' = [socket EXCEPT ![w] = None]
    /\ UNCHANGED <<worktree, release, phase, target, own, asks, crashes>>

Crash(d) ==
    /\ daemon[d].state \in {"serving", "stopping"} /\ crashes < MaxCrashes
    /\ SetState(d, "exited") /\ crashes' = crashes + 1
    /\ holder' = [holder EXCEPT ![daemon[d].worktree] = None]
    /\ UNCHANGED <<worktree, release, phase, target, own, socket, asks>>

(* Section: Allowed executions and fairness

Clients that have asked all they will and daemons that have all stopped leave
nothing to do; Rest is enabled only then, so TLC reports any other dead end.
Weak fairness says each client and daemon eventually takes its next step. No
client has to ask, no daemon has to run out of clients, and none has to be
killed.
*)
Rest ==
    /\ \A c \in Clients : phase[c] = "idle" /\ asks[c] = MaxAsks
    /\ \A d \in Daemons : daemon[d].state = "exited"
    /\ UNCHANGED vars

ClientStep(c) == Start(c) \/ Answer(c) \/ Signal(c) \/ TakeOver(c) \/ Replaced(c)

Next ==
    \/ \E c \in Clients : Ask(c) \/ ClientStep(c)
    \/ \E d \in Daemons : Settle(d) \/ RunOut(d) \/ Exit(d) \/ Crash(d)
    \/ Rest

Spec ==
    /\ Init /\ [][Next]_vars
    /\ \A c \in Clients : WF_vars(ClientStep(c))
    /\ \A d \in Daemons : WF_vars(Settle(d)) /\ WF_vars(Exit(d))

(* Section: Safety properties

At most one daemon runs a worktree's checks, however many clients ask at
once, and it runs them only while it holds the lock. A daemon is stopped for
its release only by a client of a newer one, never as the replacement another
client has just started.
*)
RunsChecks(d) == daemon[d].state \in {"serving", "stopping"}

OneDaemonPerWorktree ==
    \A d, e \in Daemons :
        RunsChecks(d) /\ RunsChecks(e) /\ d # e
            => daemon[d].worktree # daemon[e].worktree

ChecksRunUnderTheLock ==
    \A d \in Daemons : RunsChecks(d) => holder[daemon[d].worktree] = d

OnlyOutdatedDaemonsAreReplaced ==
    [][\A c \in Clients, d \in Daemons :
        phase[c] = "replacing" /\ daemon[d].state = "serving"
            /\ worktree[c] = daemon[d].worktree /\ Signal(c)
            => daemon[d].release < release[c]]_vars

(* Section: Progress properties

Under Spec fairness every client that asks is answered, and is done replacing
an outdated daemon, whatever starts, stops, is replaced or is killed meanwhile.
*)
EveryAskIsAnswered == \A c \in Clients : phase[c] # "idle" ~> phase[c] = "idle"
=============================================================================

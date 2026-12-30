/**
 * Whether a turn may end while checks fail, as the engine decides, and the correction the agent is sent when it may
 * not: once, and again only after the agent has worked on it or the failures it names change.
 */
import type { EngineInterface } from 'claude-code'
import { assert } from './assert'
import { schedule } from './delivery'
import type { State } from './state'

/**
 * How long the end of a turn waits for the engine, whose checks may run for minutes. Claude Code stops a hook after 15
 * seconds and then ignores its answer, so the turn ends first, while the answer can still be used.
 */
export const COMPLETION_MS = 10_000

/**
 * The correction for a guarded completion, reason being why the engine refuses it, or undefined when it does not;
 * submitted as a prompt of its own once, and again only for a different reason or after the agent edited since.
 */
export async function completionGuard($: EngineInterface, state: State, reason: string | undefined): Promise<string | undefined> {
  assert(reason === undefined || reason !== '', `the engine refused a completion with the reason ${JSON.stringify(reason)}; it always gives one`)
  if (reason === undefined) {
    state.completionCorrection = undefined
    return undefined
  }
  if (state.completionCorrection === reason) return reason
  if (state.completionCorrection !== undefined && !state.isEditedSinceCorrection) return reason
  state.completionCorrection = reason
  state.isEditedSinceCorrection = false
  state.isTurnRunning = false
  if (!state.isPromptQueued) {
    state.isPromptQueued = true
    await $.prompt.submit({ text: reason })
  }
  assert(state.completionCorrection === reason, `the correction ${JSON.stringify(state.completionCorrection)} is not the reason given`)
  return reason
}

/** What refusing gives, held as reason, or undefined when COMPLETION_MS pass first. */
function answeredInTime($: EngineInterface, refusing: Promise<string | undefined>): Promise<{ reason: string | undefined } | undefined> {
  assert(refusing instanceof Promise, `answeredInTime was given ${typeof refusing}; pass the engine's pending answer`)
  return new Promise((resolve, reject) => {
    const timer = $.clock.after(COMPLETION_MS, () => resolve(undefined))
    assert(timer !== undefined, `waiting for the engine left the timer as ${typeof timer}; $.clock.after returns one`)
    refusing.then(reason => { timer.cancel(); resolve({ reason }) }, error => { timer.cancel(); reject(error) })
  })
}

/**
 * Sends the correction for a turn that ended before the engine answered, once refusing gives a reason. A turn that is
 * running or queued by then gets none, as the engine is asked again when it ends; nor does a session that ended.
 */
async function correctLater($: EngineInterface, state: State, refusing: Promise<string | undefined>) {
  const { epoch } = state
  assert(!state.isTurnRunning, 'a turn that still runs was left for a later correction; end it first')
  try {
    const reason = await refusing
    if (state.epoch !== epoch || state.isTurnRunning || state.isPromptQueued) return
    const correction = await completionGuard($, state, reason)
    assert(correction === reason, `the late reason ${JSON.stringify(reason)} left the correction ${JSON.stringify(correction)}; keep the engine's reason`)
  } catch (error) {
    $.ui.toast(`overwatch: could not check the end of the turn: ${String(error)}`)
  }
}

/**
 * Ends the main agent's turn, unless refuse, which asks the engine, gives a reason: then the turn goes on and this
 * returns the correction for it. When the engine takes longer than COMPLETION_MS the turn ends, and a reason that comes
 * later starts a turn of its own. A cancelled or unsuccessful turn cannot carry out a correction pass, so it ends.
 */
export async function completeTurn($: EngineInterface, state: State, isAnswered: boolean, refuse: () => Promise<string | undefined>): Promise<string | undefined> {
  assert(typeof refuse === 'function', `completeTurn was given ${typeof refuse}; pass the function that asks the engine`)
  if (!isAnswered) {
    state.isTurnRunning = false
    // Hold automatic wakeups until the next turn starts, including queued results.
    state.isPromptQueued = true
    return undefined
  }
  const refusing = refuse()
  const answered = await answeredInTime($, refusing)
  const reason = answered && await completionGuard($, state, answered.reason)
  if (reason !== undefined) return reason
  state.isTurnRunning = false
  if (answered === undefined) {
    $.ui.toast('overwatch: checks are still running; the agent will be told if they fail')
    void correctLater($, state, refusing)
  }
  schedule($, state)
  assert(!state.isTurnRunning, 'a turn that may end is still marked running')
  return undefined
}

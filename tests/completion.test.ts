/** What the end of a turn does while the engine's checks run for longer than Claude Code lets a hook wait. */
import { expect, test } from 'claude-code/testing'
import { COMPLETION_MS } from '../hooks/completion'
import { ended, gatingProject, start } from './fixtures/gating'

const SLOW_MS = 12_000
const FAILING = 'zanity: 0 errors and 29 warnings in 1 of 1 files\n'
const RUNNING = 'overwatch: checks are still running; the agent will be told if they fail'
const leaving = { reason: 'prompt_input_exit' as const, sessionId: 's1', resume: { id: 's1' } }

test('a turn ends while slow checks run, and their failure then starts one correction', async ($, on) => {
  const { clock, calls, prompts, toasts, repair, setReport } = gatingProject(on, { stopMs: SLOW_MS })
  await $.session.start(start)
  await $.turn.start({ turnId: 't2', text: 'carry on' })
  repair()
  await clock.advance(5000)
  const completing = $.turn.complete(ended)
  await clock.advance(COMPLETION_MS)
  await completing
  expect(calls).toEqual(['complete'])
  expect(toasts).toEqual([RUNNING])
  expect(prompts).toEqual([])
  setReport(FAILING)
  await clock.advance(SLOW_MS)
  expect(prompts).toEqual([expect.stringContaining('29 warnings')])
  await $.turn.start({ turnId: 't3', text: prompts[0]! })
  const again = $.turn.complete(ended)
  await clock.advance(COMPLETION_MS)
  await again
  await clock.advance(SLOW_MS)
  expect(prompts.length).toBe(1)
  const ending = $.session.end(leaving)
  await clock.advance(1000)
  await ending
})

test('slow checks that pass start no turn', async ($, on) => {
  const { clock, calls, prompts, repair } = gatingProject(on, { stopMs: SLOW_MS })
  await $.session.start(start)
  await $.turn.start({ turnId: 't2', text: 'carry on' })
  repair()
  await clock.advance(5000)
  const completing = $.turn.complete(ended)
  await clock.advance(SLOW_MS + COMPLETION_MS)
  await completing
  expect(calls).toEqual(['complete'])
  expect(prompts).toEqual([])
  const ending = $.session.end(leaving)
  await clock.advance(1000)
  await ending
})

test('a failure found while the next turn runs waits for that turn to end', async ($, on) => {
  const { clock, prompts, repair, setReport } = gatingProject(on, { stopMs: SLOW_MS })
  await $.session.start(start)
  await $.turn.start({ turnId: 't2', text: 'carry on' })
  repair()
  await clock.advance(5000)
  const completing = $.turn.complete(ended)
  await clock.advance(COMPLETION_MS)
  await completing
  await $.turn.start({ turnId: 't3', text: 'something else' })
  setReport(FAILING)
  await clock.advance(SLOW_MS)
  expect(prompts).toEqual([])
  const second = $.turn.complete(ended)
  await clock.advance(SLOW_MS + COMPLETION_MS)
  await second
  expect(prompts.length).toBe(1)
  const ending = $.session.end(leaving)
  await clock.advance(1000)
  await ending
})

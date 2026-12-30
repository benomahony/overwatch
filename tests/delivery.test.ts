/** What a session does with a message still waiting when the engine's next answer makes part of it stale. */
import { expect, test } from 'claude-code/testing'
import type { Output } from '../hooks/daemon'
import { ended, gatingProject, start } from './fixtures/gating'

const LASTING = 'overwatch: inherited failures were fixed and are back'
const SETTLE_MS = 3000
const leaving = { reason: 'prompt_input_exit' as const, sessionId: 's1', resume: { id: 's1' } }

/** The engine's answer telling of the failures signature stands for, null for none, then of what lasts. */
function answer(news: string, signature: string | null, lasting?: string): Output {
  return {
    hookSpecificOutput: { additionalContext: lasting === undefined ? news : `${news}\n\n${lasting}` },
    overwatch: { status: null, checks: [], guarded: signature !== null, waking: false, signature, ...(lasting === undefined ? {} : { lasting }) },
  }
}

// Each session is idle and no answer wakes it, so its messages wait until the next turn starts.
for (const { name, answers, told } of [
  {
    name: 'a recovery that cancels a waiting failure still tells what lasts',
    answers: [answer('new failure', 'new'), answer('green again', null, LASTING)],
    told: LASTING,
  },
  {
    name: 'a waiting message whose failures change keeps what lasts',
    answers: [answer('first failure', 'first', LASTING), answer('second failure', 'second')],
    told: `${LASTING}\n\nsecond failure`,
  },
  {
    name: 'a recovery with nothing lasting cancels a waiting failure and is not told itself',
    answers: [answer('new failure', 'new'), answer('green again', null)],
    told: undefined,
  },
]) {
  test(name, async ($, on) => {
    const { clock, session, repair, daemon } = gatingProject(on)
    const appended = () => session.appended().map(({ message }) => message.content)
    repair()
    await $.session.start(start)
    await clock.advance(SETTLE_MS)
    for (const each of answers) {
      daemon.tell(each)
      await clock.advance(SETTLE_MS)
    }
    expect(appended()).toEqual([])
    await $.turn.start({ turnId: 't2', text: 'carry on' })
    await clock.advance(SETTLE_MS)
    expect(appended()).toEqual(told === undefined ? [] : [[{ type: 'text', text: told }]])
    await $.turn.complete(ended)
    const ending = $.session.end(leaving)
    await clock.advance(SETTLE_MS)
    await ending
  })
}

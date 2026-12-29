/** What a Claude Code session shows of the checks: its own drawing in a terminal's status line, Claude Code's elsewhere. */
import { expect, test } from 'claude-code/testing'
import { ended, gatingProject, start } from './fixtures/gating'

const STATUS_LINE = {
  plugin: 'overwatch',
  component: 'StatusLine',
  requestId: 'status-line',
  surface: 'terminal',
  props: { text: null, isManaged: false, isWorking: false, maxRows: 5, columns: 80 },
} as const
const EXIT = { reason: 'prompt_input_exit', sessionId: 's1', resume: { id: 's1' } } as const

test('the terminal shows each check whole, with a green tick or a red cross, failures first', async ($, on) => {
  const { clock, repair, statuses } = gatingProject(on, { withZig: true })
  on('ui.render', ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>my own line</Text>
  })
  repair()
  await (await $.ui.mount(STATUS_LINE)).unmount()
  await $.session.start(start)
  await clock.advance(3000)
  const ui = await $.ui.mount(STATUS_LINE)
  const texts = (await ui.findAll({ type: 'Text' })).map(({ text }) => text)
  const failing = texts.indexOf('zig ✗ Build Summary: 2/3 steps succeeded (1 failed); 0/1 tests passed (1 failed)')
  expect(texts[0]).toBe('my own line')
  expect(failing).toBeGreaterThan(0)
  expect(texts.indexOf('zanity ✓ zanity: checked 1 file, no issues found.')).toBeGreaterThan(failing)
  expect((await ui.find({ type: 'Text', text: /^✗$/ }))?.props).toMatchObject({ color: 'error' })
  expect((await ui.find({ type: 'Text', text: /^✓$/ }))?.props).toMatchObject({ color: 'success' })
  expect(statuses).toEqual([undefined])
  await ui.unmount()
  const ending = $.session.end(EXIT)
  await clock.advance(1000)
  await ending
  const after = await $.ui.mount(STATUS_LINE)
  expect((await after.findAll({ type: 'Text' })).map(({ text }) => text)).toEqual(['my own line'])
  await after.unmount()
})

test('until it is asked to draw, Claude Code draws the line, which leaves out the name it adds', async ($, on) => {
  const { clock, repair, statuses } = gatingProject(on)
  repair()
  await $.session.start(start)
  await clock.advance(3000)
  await $.turn.complete(ended)
  expect(statuses.at(-1)).toBe('passing')
  const ending = $.session.end(EXIT)
  await clock.advance(1000)
  await ending
  expect(statuses.at(-1)).toBeUndefined()
})

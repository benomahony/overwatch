/**
 * What the person sees of the checks: under the prompt in the terminal, drawn here, each check on its own with a green
 * tick or a red cross, wrapped rather than cut; the line Claude Code draws for a plugin on other surfaces, and in
 * versions of it that have no status line to draw in.
 */
import type { EngineInterface, On } from 'claude-code'
import { assert } from './assert'
import type { Output } from './daemon'
import type { State } from './state'

/** One check's latest result, as engine/engine.py's integration_report gives it. */
export type Check = { name: string; failed: boolean; detail: string }

/** Shows report's checks in place of those shown before; none when it is undefined, as when the session ends. */
export function show($: EngineInterface, state: State, report: Output['overwatch'] | undefined) {
  const checks = report?.checks ?? []
  assert(checks.every(check => check.name !== ''), `a check of ${JSON.stringify(checks)} has no name to show it by`)
  // Failures come first, so that a small window cuts passing checks before them.
  state.checks = [...checks.filter(check => check.failed), ...checks.filter(check => !check.failed)]
  assert(state.checks.length === checks.length, `${checks.length} checks were shown as ${state.checks.length}`)
  if (state.isStatusDrawn) $.ui.invalidate('ui.render')
  // Claude Code names the plugin before the line itself.
  else $.ui.status(report?.status?.replace(/^Overwatch: /, ''))
}

/** Draws the session's checks under whatever else is in the terminal's status line. */
export function drawChecks(on: On, state: State) {
  assert(state.checks.length === 0, `${state.checks.length} checks were there to draw before the session started`)
  on('ui.render', { component: 'StatusLine' }, async ($, e, next) => {
    if (!state.isStatusDrawn) {
      state.isStatusDrawn = true
      $.ui.status(undefined)
    }
    const beneath = await next(e)
    if (state.checks.length === 0) return beneath
    const { Box, Text } = $.ui.resolve(e)
    const drawn = state.checks.map(({ name, failed, detail }) => h(Text, failed ? { color: 'error' } : {}, [
      `${name} `,
      h(Text, { color: failed ? 'error' : 'success' }, [failed ? '✗' : '✓']),
      h(Text, failed ? {} : { dimColor: true }, [` ${detail}`]),
    ]))
    assert(drawn.length === state.checks.length, `${state.checks.length} checks were drawn as ${drawn.length}`)
    return h(Box, { flexDirection: 'column' }, [
      beneath,
      h(Box, { flexDirection: 'row', flexWrap: 'wrap', columnGap: 2 }, [h(Text, { dimColor: true }, ['overwatch']), ...drawn]),
    ]) as typeof beneath
  })
}

/**
 * One session of the host named by the first argument in the project named by the second, run as a process of its own so
 * it has the environment its host would give it; prints what the daemon answered it, or what the session shows.
 */
import assert from 'node:assert/strict'

import { serialChecker } from '../../engine/check.js'
import { claudeHost } from './claude-host.mjs'
import { piHost, v1Host, v2Host } from './integration-model-host.mjs'

const [name, project] = process.argv.slice(2)
const outputs = [], answer = serialChecker()

/** Asks the checker each host's plugin uses, keeping its answers. */
async function check(payload) {
  const output = await answer(payload)
  outputs[outputs.length] = output
  return output
}

const hosts = {
  claude: () => claudeHost(project, { id: name }, process.env),
  pi: () => piHost(project, check, { id: name }),
  opencode1: () => v1Host(project, check, outputs, { id: name }),
  opencode2: () => v2Host(project, check, outputs, { id: name }),
}
assert(name in hosts && project?.startsWith('/'), `shared-client was given ${name} and ${project}; pass one of ${Object.keys(hosts)} and the project's absolute path`)
const host = await hosts[name]()
await host.start()
console.log(JSON.stringify([host.observation(), ...outputs]))
await host.close()

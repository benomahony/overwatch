/**
 * Every client in one project uses one daemon: each host's own adapter starts a session there in turn, with the
 * environment that host gives it, a home directory of the test's own and nothing naming where the daemon keeps its state.
 */
import assert from 'node:assert/strict'
import { execFile, execFileSync, spawnSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

import { daemonPids, stopDaemons } from './fixtures/daemons.mjs'

const ROOT = fileURLToPath(new URL('..', import.meta.url))
/** How each client shows the project's failing check: its result, or, as a session starts, that it was failing already. */
const TOLD = /RESULT: FAIL|inherited backlog in 1 checks/
/** Connects the Neovim plugin to the project in its working directory and prints the first status line it draws. */
const EDITOR = [
  "local overwatch = require('overwatch')",
  'overwatch.start(vim.uv.cwd())',
  "vim.wait(20000, function() return overwatch.status() ~= '' end, 20)",
  'io.stdout:write(overwatch.status())',
  'overwatch.stop()',
].join(' ')

/** The command that starts a session of the host whose plugin runs in Node. */
const inNode = name => project => ['node', join(ROOT, 'tests', 'fixtures', 'shared-client.mjs'), name, project]
/** Each client's name and the command that starts it in a project. */
const CLIENTS = [
  ['claude', inNode('claude')], ['pi', inNode('pi')], ['opencode1', inNode('opencode1')], ['opencode2', inNode('opencode2')],
  ['codex', () => ['python3', join(ROOT, 'integrations', 'codex.py')]],
  ['nvim', () => ['nvim', '--headless', '-u', 'NONE', '--cmd', `set rtp^=${ROOT}`, '-c', `lua ${EDITOR}`, '-c', 'qa!']],
]

/** A git project with one failing check, which keeps running and notes each start, in the home directory its clients share. */
class SharedProject {
  constructor(t) {
    this.root = realpathSync(mkdtempSync(join('/tmp', 'ow-shared-')))
    this.directory = join(this.root, 'project')
    this.data = join(this.root, '.cache', 'overwatch')
    this.starts = join(this.root, 'starts.txt')
    t.after(async () => { await stopDaemons(this.data); rmSync(this.root, { recursive: true, force: true }) })
    execFileSync('git', ['init', '-q', this.directory])
    const watch = `import time\nopen(${JSON.stringify(this.starts)}, "a").write("started\\n")\nprint("RESULT: FAIL", flush=True)\ntime.sleep(120)\n`
    writeFileSync(join(this.directory, '.overwatch.json'), JSON.stringify({
      name: 'fixture', argv: ['python3', '-c', watch], summary: '^RESULT:.*$', failed: 'FAIL', settle: 0.05,
      watchers: { zanity: { enabled: false }, git: { enabled: false } },
    }))
    assert(!existsSync(this.data), `${this.data} exists before any client has started a daemon`)
  }

  /** Starts the client named name with argv, giving what it printed; its host names a directory of its own for plugins. */
  start(name, argv) {
    const [command, ...args] = argv, own = join(this.root, `${name}-plugin-data`)
    const env = { ...process.env, HOME: this.root, PLUGIN_DATA: own }
    delete env.OVERWATCH_DATA
    assert(typeof command === 'string', `${name} was given no command to start it`)
    return new Promise((resolve, reject) => {
      const child = execFile(command, args, { cwd: this.directory, env, timeout: 60_000 }, (error, stdout, stderr) => {
        if (error) return reject(new Error(`${name} failed: ${stderr}`, { cause: error }))
        assert(!existsSync(own), `${name} kept overwatch's state in ${own}, where no other client looks`)
        resolve(stdout)
      })
      child.stdin.end(JSON.stringify({ hook_event_name: 'SessionStart', session_id: name, cwd: this.directory }))
    })
  }

  /** How many times the project's check has started. */
  checkStarts() {
    const lines = readFileSync(this.starts, 'utf8').split('\n').filter(line => line !== '')
    assert(lines.every(line => line === 'started'), `the check noted ${lines}, not each start`)
    return lines.length
  }
}

/** Whether a client can start here: only Neovim may be missing, and not in CI, whose job for this test installs it. */
function isInstalled([name]) {
  if (name !== 'nvim') return true
  const { error } = spawnSync(name, ['--version'], { stdio: 'ignore' })
  assert(error === undefined || error.code === 'ENOENT', `${name} --version could not start: ${error}`)
  assert(error === undefined || !process.env.CI, `${name} is not on PATH: ${error}; install it before this test`)
  return error === undefined
}

test('clients started one after another share one daemon, which starts the check once', async t => {
  const project = new SharedProject(t), pids = new Set()
  for (const [name, command] of CLIENTS.filter(isInstalled)) {
    assert.match(await project.start(name, command(project.directory)), TOLD, `${name} was not given the check's result`)
    for (const pid of daemonPids(project.data)) pids.add(pid)
  }
  assert.equal(pids.size, 1, `the clients were answered by processes ${[...pids]}`)
  assert.equal(project.checkStarts(), 1)
})

test('clients started at the same moment share one daemon, which starts the check once', async t => {
  const project = new SharedProject(t)
  const clients = CLIENTS.filter(isInstalled)
  const told = await Promise.all(clients.map(([name, command]) => project.start(name, command(project.directory))))
  told.forEach((text, index) => assert.match(text, TOLD, `${clients[index][0]} was not given the check's result`))
  assert.equal(daemonPids(project.data).length, 1)
  assert.equal(project.checkStarts(), 1)
})

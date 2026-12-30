/** The watcher daemons a replay's engine started, stopped when the replay ends. */
import assert from 'node:assert/strict'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

/** The process id each watcher daemon serving from data wrote in the lock it holds; none when none has started there. */
export function daemonPids(data) {
  const locks = existsSync(data) ? readdirSync(data).filter(name => /^daemon-.*\.lock$/.test(name)) : []
  const pids = locks.map(name => Number(readFileSync(join(data, name), 'utf8').trim()))
  assert(pids.every(pid => Number.isInteger(pid) && pid >= 0), `the locks ${locks} in ${data} name processes ${pids}`)
  return pids
}

/**
 * Stops each watcher daemon whose lock in data names it, and waits for it to exit, as tests/daemons.py does. Every
 * replay must have started one, for its watch command, or its checks never went through the daemon.
 */
export async function stopDaemons(data) {
  const found = daemonPids(data)
  assert(found.length > 0, `the replay left no daemon lock in ${data}; its checks did not go through the daemon`)
  const pids = found.filter(pid => pid > 0)
  const running = pid => { try { process.kill(pid, 0); return true } catch { return false } }
  for (const pid of pids.filter(running)) process.kill(pid, 'SIGTERM')
  for (let attempt = 0; attempt < 100 && pids.some(running); attempt++) await delay(50)
  assert(!pids.some(running), `daemons ${pids} still serve ${data} after SIGTERM`)
}

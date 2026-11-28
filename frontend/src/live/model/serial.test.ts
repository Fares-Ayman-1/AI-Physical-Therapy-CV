// Model runs never overlap (onnxruntime-web's WebAssembly runtime fails when they do).
import { describe, expect, it } from 'vitest'

import { queued, serialSession } from './serial'

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

describe('queued model runs', () => {
  it('runs one at a time, in order, and goes on after a failure', async () => {
    const log: string[] = []
    let running = 0
    const job = (name: string, fail = false) => async () => {
      running += 1
      expect(running).toBe(1)
      log.push(`start ${name}`)
      await sleep(5)
      log.push(`end ${name}`)
      running -= 1
      if (fail) throw new Error(name)
      return name
    }
    const results = await Promise.allSettled([queued(job('a')), queued(job('b', true)), queued(job('c'))])
    expect(results.map((r) => r.status)).toEqual(['fulfilled', 'rejected', 'fulfilled'])
    expect(log).toEqual(['start a', 'end a', 'start b', 'end b', 'start c', 'end c'])
  })

  it('queues the runs of different sessions together', async () => {
    let running = 0
    let most = 0
    const session = () => ({ run: async () => { running += 1; most = Math.max(most, running); await sleep(3); running -= 1; return {} } })
    const a = serialSession(session()), b = serialSession(session())
    await Promise.all([a.run({}), b.run({}), a.run({})])
    expect(most).toBe(1)
  })
})

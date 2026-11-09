import { describe, expect, it } from 'vitest'

import { demoAt, LOOP_SECONDS, REPS, REST_ANGLE, START_SECONDS, STILL, TARGET, TOLERANCE } from './kneeDemo'

const frames = Array.from({ length: Math.ceil(LOOP_SECONDS * 60) }, (_, i) => demoAt(i / 60))

describe('landing demo session', () => {
  it('keeps the knee between hanging and straight, never past 180 degrees', () => {
    for (const f of frames) {
      expect(f.angle).toBeGreaterThanOrEqual(REST_ANGLE)
      expect(f.angle).toBeLessThanOrEqual(Math.min(180, TARGET + 5))
    }
  })

  it('counts the 10 repetitions one by one, never backwards', () => {
    let last = 0
    for (const f of frames) {
      expect(f.done - last === 0 || f.done - last === 1).toBe(true)
      last = f.done
    }
    expect(last).toBe(REPS)
  })

  it('flags the short repetitions and praises the others, like the real rules', () => {
    const holds = new Map<number, string>()
    for (const f of frames) if (f.phase === 'hold') holds.set(f.done, `${Math.round(f.angle)} ${f.feedback}`)
    expect(holds.size).toBe(REPS)
    for (const value of holds.values()) {
      const [angle, feedback] = value.split(' ')
      expect(feedback).toBe(Number(angle) >= TARGET - TOLERANCE ? 'good' : 'fix')
    }
    expect([...holds.values()].filter((v) => v.endsWith('fix'))).toHaveLength(2)
  })

  it('starts the 3D loop at the moment the still picture shows', () => {
    expect(demoAt(START_SECONDS)).toEqual(STILL)
    expect(STILL).toMatchObject({ done: 7, phase: 'hold', feedback: 'fix' })
  })

  it('loops: the same moment one loop later looks the same', () => {
    expect(demoAt(5.3)).toEqual(demoAt(5.3 + LOOP_SECONDS))
    expect(demoAt(-1)).toEqual(demoAt(LOOP_SECONDS - 1))
  })
})

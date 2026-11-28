// The recorder turns live frames into the numbers model A reads: a synthetic person (pixels, image y down, ~30
// frames per second with uneven timing) bends the right elbow from 160 to 70 degrees three times.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { describe, expect, it } from 'vitest'

import type { Point } from '../engine/geometry'
import { NAMES } from '../engine/geometry'
import { BUNDLE } from './quality'
import { RepRecorder } from './recorder'

const spec = JSON.parse(readFileSync(join(import.meta.dirname, '../../../public/models', BUNDLE, 'quality/model.json'), 'utf8'))
const SUMMARIES: string[] = spec.inputs.names.filter((n: string) => n.includes('__'))

function person(elbowDeg: number): Point[] {
  const xy: Point[] = Array.from({ length: 33 }, () => [320, 100] as const)
  const put = (name: string, p: Point) => (xy[NAMES[name]] = p)
  const still: [string, Point][] = [
    ['nose', [320, 80]], ['left_shoulder', [380, 160]], ['right_shoulder', [260, 160]], ['left_elbow', [395, 240]],
    ['left_wrist', [400, 320]], ['left_hip', [360, 330]], ['right_hip', [280, 330]], ['left_knee', [365, 430]],
    ['right_knee', [275, 430]], ['left_ankle', [368, 530]], ['right_ankle', [272, 530]],
  ]
  for (const [name, p] of still) put(name, p)
  const shoulder: Point = [260, 160]
  const elbow: Point = [250, 240]
  put('right_elbow', elbow)
  // the forearm: the elbow -> shoulder direction turned by elbowDeg, so the angle at the elbow is elbowDeg
  const up = Math.atan2(shoulder[1] - elbow[1], shoulder[0] - elbow[0])
  const dir = up - (elbowDeg * Math.PI) / 180
  put('right_wrist', [elbow[0] + 80 * Math.cos(dir), elbow[1] + 80 * Math.sin(dir)])
  return xy
}

describe('RepRecorder', () => {
  it("gives the pipeline's summary numbers for each rep", () => {
    const rec = new RepRecorder()
    const vis = Array<number>(33).fill(0.9)
    const reps: [number, number][] = []
    let t = 10
    for (let r = 0; r < 3; r++) {
      const start = t
      for (let i = 0; i <= 90; i++) {
        const u = i / 90
        rec.push(person(160 - 90 * (0.5 - 0.5 * Math.cos(2 * Math.PI * u))), vis, t)
        t += 1 / 30 + (i % 3 === 0 ? 0.004 : -0.002)
      }
      reps.push([start, t])
      for (let i = 0; i < 20; i++, t += 1 / 30) rec.push(person(160), vis, t) // rest between reps
    }
    const results = reps.map(([a, b]) => rec.repDone(a, b))
    for (const f of results) {
      expect(f).not.toBeNull()
      expect(Object.keys(f!.summary)).toEqual(SUMMARIES)
      expect(f!.summary.elbow_right__min).toBeGreaterThan(68)
      expect(f!.summary.elbow_right__min).toBeLessThan(80) // the pipeline's smoothing rounds off the turning point
      expect(f!.summary.elbow_right__max).toBeCloseTo(160, 0)
      expect(f!.summary.elbow_right__reliable_share).toBe(1)
      expect(f!.summary.elbow_right__t_min).toBeGreaterThan(0.4)
      expect(f!.summary.elbow_right__t_min).toBeLessThan(0.6)
      expect(Math.abs(f!.nFrames - 3.03 * 30)).toBeLessThanOrEqual(2)
      expect(f!.durationS).toBeCloseTo(f!.nFrames / 30, 3)
    }
  })

  it('starts again for a new set, and gives nothing without shoulders and hips', () => {
    const rec = new RepRecorder()
    for (let i = 0; i < 30; i++) rec.push(null, null, i / 30)
    expect(rec.repDone(0, 1)).toBeNull()
    rec.reset()
    expect(rec.repDone(0, 1)).toBeNull()
  })
})

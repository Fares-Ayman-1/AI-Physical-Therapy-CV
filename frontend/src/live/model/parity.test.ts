// Feature parity (guide docs/models/08 §3): the TypeScript port must give the pipeline's numbers. The fixture holds
// MediaPipe video recordings as the pipeline received them and the summaries Python computed for each rep
// (made by `python -m models.export.parity`). Every number must match within 0.0001 (measured: at most 3.1e-5, two
// float32 steps), except speed_p95 within 0.001 deg/s: numpy's 32-bit arccos and arctan2 can differ from
// JavaScript's in the last bit (1.5e-5 deg at 150 deg), and a speed divides angle steps by 1/30 s (measured: at
// most 6.4e-4 deg/s).
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { describe, expect, it } from 'vitest'

import { cleanVideo, N_JOINTS, slice } from './clean'
import { frameFeatures, referenceLengths, round4, summarize } from './features'

type Rep = { rep_id: string; a: number; b: number; expected: Record<string, number | null> }
type Rec = { rec_id: string; usual_torso: number; frames: number; frames_clean: number; t: string; xy: string; conf: string; reps: Rep[] }

const TOL = 1e-4
const SPEED_TOL = 1e-3
const fixture = JSON.parse(readFileSync(join(import.meta.dirname, '__fixtures__/parity.json'), 'utf8')) as { recordings: Rec[] }

function decode(b64: string, kind: 'f4' | 'f8'): Float64Array {
  const bytes = Buffer.from(b64, 'base64')
  const view = kind === 'f4' ? new Float32Array(bytes.buffer, bytes.byteOffset, bytes.length / 4)
    : new Float64Array(bytes.buffer, bytes.byteOffset, bytes.length / 8)
  return Float64Array.from(view)
}

describe('feature parity with the Python pipeline', () => {
  for (const rec of fixture.recordings) {
    it(rec.rec_id, () => {
      const raw = { xy: decode(rec.xy, 'f4'), conf: decode(rec.conf, 'f4'), t: decode(rec.t, 'f8') }
      expect(raw.t.length).toBe(rec.frames)
      expect(raw.xy.length).toBe(rec.frames * N_JOINTS * 2)
      const clean = cleanVideo(raw, rec.usual_torso)
      expect(clean?.n).toBe(rec.frames_clean)
      const reps = rec.reps.map((r) => slice(clean!, r.a, r.b))
      const ref = referenceLengths(reps)
      const worst = { diff: 0, where: '' }
      rec.reps.forEach((r, k) => {
        const got = summarize(frameFeatures(reps[k], ref), reps[k].t)
        expect(Object.keys(got)).toEqual(Object.keys(r.expected))
        for (const [name, want] of Object.entries(r.expected)) {
          const value = got[name]
          if (want === null) {
            expect(value, `${r.rep_id} ${name}`).toBeNaN()
            continue
          }
          const d = Math.abs(value - want) / (name.endsWith('__speed_p95') ? SPEED_TOL / TOL : 1)
          if (!(d <= worst.diff)) Object.assign(worst, { diff: d, where: `${r.rep_id} ${name}: ${value} vs ${want}` })
        }
      })
      expect(worst.diff, worst.where).toBeLessThanOrEqual(TOL)
    })
  }

  it("rounds like Python's round(x, 4)", () => {
    expect(round4(0.03125)).toBe(0.0312) // a tie: half to even
    expect(round4(0.03135)).toBe(0.0314) // not a tie in binary
    expect(round4(2 / 3)).toBe(0.6667)
    expect(round4(1)).toBe(1)
  })
})

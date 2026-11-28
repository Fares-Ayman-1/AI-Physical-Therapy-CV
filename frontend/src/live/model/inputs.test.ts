// Parity of models B's and E's inputs with Python (phase 11). From the same raw MediaPipe recordings as
// parity.test.ts, the app's cleaning and features, then the joint window, the 64-frame sequence and the centred
// window's summaries, compared with what Python gives for the pipeline's reps (made by
// `python -m models.export.parity_inputs`). Tolerance: 1e-4 relative to max(1, |value|) (float32 steps), and
// 1e-3 for speeds (the angle speeds divide float32 angle steps by 1/30 s, see parity.test.ts).
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

import { describe, expect, it } from 'vitest'

import { cleanVideo, slice } from './clean'
import { frameFeatures, referenceLengths, summarize } from './features'
import { frameChannels, joints65, jointWindow, resample64, treesWindow } from './inputs'

type Rep = { rep_id: string; a: number; b: number }
type Rec = { rec_id: string; usual_torso: number; t: string; xy: string; conf: string; reps: Rep[] }
type Want = { joints: (number | null)[][]; seq: (number | null)[][]; window: Record<string, number | null> }

const dir = join(import.meta.dirname, '__fixtures__')
const parity = JSON.parse(readFileSync(join(dir, 'parity.json'), 'utf8')) as { recordings: Rec[] }
const want = (JSON.parse(readFileSync(join(dir, 'parity_inputs.json'), 'utf8')) as { reps: Record<string, Want> }).reps

function decode(b64: string, kind: 'f4' | 'f8'): Float64Array {
  const bytes = Buffer.from(b64, 'base64')
  const view = kind === 'f4' ? new Float32Array(bytes.buffer, bytes.byteOffset, bytes.length / 4)
    : new Float64Array(bytes.buffer, bytes.byteOffset, bytes.length / 8)
  return Float64Array.from(view)
}

function worst(got: number[][], exp: (number | null)[][], tol: (row: number) => number) {
  let w = 0
  expect(got.length).toBe(exp.length)
  exp.forEach((row, i) => {
    expect(got[i].length).toBe(row.length)
    row.forEach((v, k) => {
      if (v === null) return expect(got[i][k]).toBeNaN()
      w = Math.max(w, Math.abs(got[i][k] - v) / Math.max(1, Math.abs(v)) / tol(i))
    })
  })
  return w
}

describe('models B and E get the same inputs as in Python', () => {
  const reps = parity.recordings.flatMap((rec) => {
    const raw = { xy: decode(rec.xy, 'f4'), conf: decode(rec.conf, 'f4'), t: decode(rec.t, 'f8') }
    const clean = cleanVideo(raw, rec.usual_torso)!
    const cuts = rec.reps.map((r) => slice(clean, r.a, r.b))
    const ref = referenceLengths(cuts)
    return rec.reps.map((r, k) => ({ id: r.rep_id, frames: cuts[k], ref })).filter((r) => r.id in want)
  })

  it('covers the fixture', () => {
    expect(reps.length).toBe(Object.keys(want).length)
  })

  for (const r of reps) {
    it(r.id, () => {
      const w = want[r.id]
      const feats = frameFeatures(r.frames, r.ref)
      // joint speeds: channels 26-51 (rows of the [65][60] window)
      expect(worst(jointWindow(joints65(r.frames)), w.joints, (ch) => (ch >= 26 && ch < 52 ? 10 : 1) * 1e-4))
        .toBeLessThanOrEqual(1)
      // angle speeds: channels 16-23
      expect(worst(resample64(frameChannels(feats)), w.seq, (ch) => (ch >= 16 && ch < 24 ? 10 : 1) * 1e-4))
        .toBeLessThanOrEqual(1)
      const tw = treesWindow(feats)
      const got = summarize(tw.rows, tw.t)
      expect(Object.keys(got)).toEqual(Object.keys(w.window))
      for (const [name, v] of Object.entries(w.window)) {
        if (v === null) {
          expect(got[name], name).toBeNaN()
          continue
        }
        const tol = (name.endsWith('__speed_p95') ? 1e-3 : 1e-4) * Math.max(1, Math.abs(v))
        expect(Math.abs(got[name] - v), name).toBeLessThanOrEqual(tol)
      }
    })
  }

  it('pads short reps the way each model was trained', () => {
    const seq = Array.from({ length: 51 }, (_, i) => [i])
    const j = jointWindow(seq)[0]
    expect(j.slice(0, 6)).toEqual([0, 0, 0, 0, 0, 0]) // floor((51 - 60) / 2) = -5: five copies, then frame 0
    expect(j.at(-1)).toBe(50)
    expect(j.filter((v) => v === 50)).toHaveLength(5)
    const t = treesWindow(seq).rows.map((r) => r[0])
    expect(t.filter((v) => v === 0)).toHaveLength(5) // (60 - 51) // 2 = 4 copies + frame 0
    expect(t.filter((v) => v === 50)).toHaveLength(6)
  })
})

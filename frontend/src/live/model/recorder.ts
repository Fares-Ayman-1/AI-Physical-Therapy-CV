// Keeps the raw pose frames of the current set and, when a rep ends, works out the rep's summary numbers the way
// the training data was made: the set is one "recording" (clean.ts), the rep is cut from it by the counter's start
// and end times, and the limbs' real lengths come from the set's reps so far (the pipeline used all reps of the
// set; the app cannot wait for the last one). Differences from training that remain: the rep edges come from the
// app's counter, not the pipeline's cutter, and medians use the set so far, not the whole set.
import type { Pose } from '../engine/geometry'
import type { CleanFrames } from './clean'
import { cleanVideo, MEDIAPIPE_INDEX, N_JOINTS, nanMedian, slice, TARGET_FPS } from './clean'
import { frameFeatures, referenceLengths, summarize } from './features'

/** The rep's summaries (model A), and its cleaned frames and per-frame features (models B and E). */
export type RepFeatures = {
  summary: Record<string, number>
  nFrames: number
  durationS: number
  frames?: CleanFrames
  feats?: number[][]
}

const MIN_CONF = 0.5
const MAX_SET_SECONDS = 15 * 60 // a set longer than this keeps only its last 15 minutes

export class RepRecorder {
  private xy: number[] = []
  private conf: number[] = []
  private t: number[] = []
  private reps: [number, number][] = []

  /** Between sets: a new recording. */
  reset() {
    this.xy = []
    this.conf = []
    this.t = []
    this.reps = []
  }

  /** One camera frame: the 33 landmarks in pixels (image y down) and their visibility, or null = nobody seen. */
  push(pose: Pose | null, vis: readonly number[] | null, t: number) {
    for (let k = 0; k < N_JOINTS; k++) {
      const m = MEDIAPIPE_INDEX[k]
      const p = pose?.[m]
      this.xy.push(p ? p[0] : Number.NaN, p ? -p[1] : Number.NaN) // y up, as the pipeline's axes
      this.conf.push(p && vis ? vis[m] : 0)
    }
    this.t.push(t)
    const tooOld = this.t.findIndex((x) => x >= t - MAX_SET_SECONDS)
    if (tooOld > 0) {
      this.t.splice(0, tooOld)
      this.xy.splice(0, tooOld * N_JOINTS * 2)
      this.conf.splice(0, tooOld * N_JOINTS)
    }
  }

  /** The rep that the counter saw from `startT` to `endT` (seconds, the same clock as push). null when the
   *  frames cannot be cleaned (for example: shoulders and hips never seen). */
  repDone(startT: number, endT: number): RepFeatures | null {
    this.reps.push([startT, endT])
    const raw = { xy: Float64Array.from(this.xy), conf: Float64Array.from(this.conf), t: Float64Array.from(this.t) }
    const clean = cleanVideo(raw, usualTorso(raw))
    if (!clean) return null
    const cuts = this.reps.map(([a, b]) => cut(clean, a, b)).filter((c): c is CleanFrames => c !== null)
    const rep = cut(clean, startT, endT)
    if (!rep) return null
    const feats = frameFeatures(rep, referenceLengths(cuts))
    const summary = summarize(feats, rep.t)
    return { summary, nFrames: rep.n, durationS: Math.round((rep.n / TARGET_FPS) * 1000) / 1000, frames: rep, feats }
  }
}

/** The cleaned frames from startT to endT; null when fewer than 2. */
function cut(c: CleanFrames, startT: number, endT: number): CleanFrames | null {
  let a = 0
  while (a < c.n && c.t[a] < Math.fround(startT)) a++
  let b = c.n - 1
  while (b >= 0 && c.t[b] > Math.fround(endT)) b--
  return b - a >= 1 ? slice(c, a, b) : null
}

/** The person's usual torso length: the pipeline takes the median over their recordings with the low-confidence
 *  points removed; the app has this set only. */
function usualTorso(raw: { xy: Float64Array; conf: Float64Array; t: Float64Array }): number {
  const n = raw.t.length
  const len: number[] = []
  const ok = (i: number, j: number) => raw.conf[i * N_JOINTS + j] >= MIN_CONF
  const v = (i: number, j: number, d: number) => raw.xy[(i * N_JOINTS + j) * 2 + d]
  for (let i = 0; i < n; i++) {
    if (![1, 2, 7, 8].every((j) => ok(i, j))) {
      len.push(Number.NaN)
      continue
    }
    const dx = (v(i, 1, 0) + v(i, 2, 0)) / 2 - (v(i, 7, 0) + v(i, 8, 0)) / 2
    const dy = (v(i, 1, 1) + v(i, 2, 1)) / 2 - (v(i, 7, 1) + v(i, 8, 1)) / 2
    len.push(Math.hypot(dx, dy))
  }
  return nanMedian(len)
}

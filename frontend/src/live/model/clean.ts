// Port of data_pipeline/clean.py for MediaPipe video (the path KERAAL and MobiPhysio took), so the AI models
// see the frames exactly as in training. Steps, in the pipeline's order:
//   0 left/right swaps fixed   1 low confidence -> missing   1b impossible bodies -> missing
//   2 spikes removed           3 trimmed to frames with shoulders and hips
//   4 resampled to 30 fps      5 centred on the hips, 1 = torso length   6 One-Euro smoothing
// The result is rounded to 32-bit floats, as the pipeline stores it. Checked against Python in parity.test.ts.

/** The 13 common joints (data_pipeline/skeletons.py COMMON_13) and their MediaPipe Pose numbers. */
export const JOINTS = [
  'head', 'left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow', 'left_wrist', 'right_wrist',
  'left_hip', 'right_hip', 'left_knee', 'right_knee', 'left_ankle', 'right_ankle',
] as const
export const MEDIAPIPE_INDEX = [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
export const N_JOINTS = 13
export const J = Object.fromEntries(JOINTS.map((n, i) => [n, i])) as Record<(typeof JOINTS)[number], number>

const LS = J.left_shoulder, RS = J.right_shoulder, LH = J.left_hip, RH = J.right_hip
const CORE = [LS, RS, LH, RH]
const SWAP_GROUPS: [number[], number[]][] = [
  [[J.left_elbow, J.left_wrist], [J.right_elbow, J.right_wrist]],
  [[J.left_knee, J.left_ankle], [J.right_knee, J.right_ankle]],
]
export const TARGET_FPS = 30
const MAX_GAP_S = 0.5
const MIN_CONF = 0.5
const SPIKE_TORSO = 0.25
const SPIKE_MAX_FRAMES = 3
const SPIKE_MAX_SPAN_S = 0.6
const SWAP_MIN_JUMP = 0.2
const SWAP_RATIO = 0.5
const ONE_EURO = { minCutoff: 1.2, beta: 1.15, dCutoff: 1.0 }
const UPSIDE_DOWN_DEG = 120
const BODY_SIZE_RANGE = [0.6, 1.5]

/** Frames of one recording: xy [T * 13 * 2] (x right, y UP, any unit), conf [T * 13] 0-1, t [T] seconds. */
export type RawFrames = { xy: Float64Array; conf: Float64Array; t: Float64Array }
/** Cleaned frames: xy [T * 13 * 2] in torso units (float32 values), t [T] at 30 fps (float32 values). */
export type CleanFrames = { xy: Float64Array; t: Float64Array; n: number }

const at = (j: number, d: number, i: number) => (i * N_JOINTS + j) * 2 + d

// ---------------------------------------------------------------- numpy helpers
/** numpy's quantile (method "linear") of the finite values; NaN when there are none. */
export function nanQuantile(values: ArrayLike<number>, q: number): number {
  const v = Array.from(values).filter(Number.isFinite).sort((a, b) => a - b)
  if (!v.length) return Number.NaN
  const virtual = (v.length - 1) * q
  const lo = Math.floor(virtual)
  const hi = Math.min(lo + 1, v.length - 1)
  const g = virtual - lo
  const a = v[lo], b = v[hi]
  const diff = b - a
  return g >= 0.5 ? b - diff * (1 - g) : a + diff * g
}
/** numpy's nanmedian: the middle value, or the mean of the two middle values. */
export function nanMedian(values: ArrayLike<number>): number {
  const v = Array.from(values).filter(Number.isFinite).sort((a, b) => a - b)
  if (!v.length) return Number.NaN
  const h = v.length >> 1
  return v.length % 2 ? v[h] : (v[h - 1] + v[h]) / 2
}

function torsoLength(xy: Float64Array, n: number): number {
  const len = new Float64Array(n)
  for (let i = 0; i < n; i++) {
    const dx = (xy[at(LS, 0, i)] + xy[at(RS, 0, i)]) / 2 - (xy[at(LH, 0, i)] + xy[at(RH, 0, i)]) / 2
    const dy = (xy[at(LS, 1, i)] + xy[at(RS, 1, i)]) / 2 - (xy[at(LH, 1, i)] + xy[at(RH, 1, i)]) / 2
    len[i] = Math.hypot(dx, dy)
  }
  return nanMedian(len)
}

const finiteJoint = (xy: Float64Array, j: number, i: number) =>
  Number.isFinite(xy[at(j, 0, i)]) && Number.isFinite(xy[at(j, 1, i)])

function setMissing(xy: Float64Array, j: number, i: number) {
  xy[at(j, 0, i)] = Number.NaN
  xy[at(j, 1, i)] = Number.NaN
}

// ---------------------------------------------------------------- the steps
function fixSwaps(xy: Float64Array, conf: Float64Array, n: number, minJump: number) {
  const last = xy.slice(0, N_JOINTS * 2)
  const dist = (i: number, j: number, k: number) =>
    Math.hypot(xy[at(j, 0, i)] - last[k * 2], xy[at(j, 1, i)] - last[k * 2 + 1])
  for (let i = 1; i < n; i++) {
    for (const [left, right] of SWAP_GROUPS) {
      const all = [...left, ...right]
      if (!all.every((j) => finiteJoint(xy, j, i) && Number.isFinite(last[j * 2]) && Number.isFinite(last[j * 2 + 1]))) continue
      let keep = 0, swap = 0
      for (let k = 0; k < left.length; k++) {
        keep += dist(i, left[k], left[k]) + dist(i, right[k], right[k])
        swap += dist(i, left[k], right[k]) + dist(i, right[k], left[k])
      }
      if (keep > minJump && swap < SWAP_RATIO * keep) {
        for (let k = 0; k < left.length; k++) {
          for (const d of [0, 1]) {
            const a = at(left[k], d, i), b = at(right[k], d, i)
            ;[xy[a], xy[b]] = [xy[b], xy[a]]
          }
          const a = i * N_JOINTS + left[k], b = i * N_JOINTS + right[k]
          ;[conf[a], conf[b]] = [conf[b], conf[a]]
        }
      }
    }
    for (let j = 0; j < N_JOINTS; j++) {
      if (finiteJoint(xy, j, i)) {
        last[j * 2] = xy[at(j, 0, i)]
        last[j * 2 + 1] = xy[at(j, 1, i)]
      }
    }
  }
}

function wrongBodyFrames(xy: Float64Array, n: number, usualTorso: number | null): boolean[] {
  const cosLimit = Math.cos((UPSIDE_DOWN_DEG * Math.PI) / 180)
  const bad: boolean[] = new Array(n).fill(false)
  for (let i = 0; i < n; i++) {
    const vx = (xy[at(LS, 0, i)] + xy[at(RS, 0, i)]) / 2 - (xy[at(LH, 0, i)] + xy[at(RH, 0, i)]) / 2
    const vy = (xy[at(LS, 1, i)] + xy[at(RS, 1, i)]) / 2 - (xy[at(LH, 1, i)] + xy[at(RH, 1, i)]) / 2
    const length = Math.hypot(vx, vy)
    if (!(Number.isFinite(length) && length > 0)) continue
    bad[i] = vy / length < cosLimit
    if (usualTorso !== null && Number.isFinite(usualTorso) && usualTorso > 0) {
      const ratio = length / usualTorso
      bad[i] ||= ratio < BODY_SIZE_RANGE[0] || ratio > BODY_SIZE_RANGE[1]
    }
  }
  return bad
}

function removeSpikes(xy: Float64Array, t: Float64Array, n: number, limit: number) {
  for (let j = 0; j < N_JOINTS; j++) {
    const ok: number[] = []
    for (let i = 0; i < n; i++) if (finiteJoint(xy, j, i)) ok.push(i)
    const m = ok.length
    const qx = ok.map((i) => xy[at(j, 0, i)]), qy = ok.map((i) => xy[at(j, 1, i)]), tq = ok.map((i) => t[i])
    const d = (a: number, b: number) => Math.hypot(qx[a] - qx[b], qy[a] - qy[b])
    const bad = new Array<boolean>(m).fill(false)
    for (let width = 1; width <= SPIKE_MAX_FRAMES; width++) {
      if (m < width + 2) break
      for (let s = 0; s < m - width - 1; s++) {
        const e = s + width + 1
        let spike = d(s, e) < limit / 2 && tq[e] - tq[s] <= SPIKE_MAX_SPAN_S
        for (let k = 1; k <= width && spike; k++) spike = d(s + k, s) > limit && d(s + k, e) > limit
        if (spike) for (let k = 1; k <= width; k++) bad[s + k] = true
      }
    }
    bad.forEach((b, k) => b && setMissing(xy, j, ok[k]))
  }
}

/** numpy.searchsorted(sorted, x, side="right") */
function searchRight(sorted: number[], x: number): number {
  let lo = 0, hi = sorted.length
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (sorted[mid] <= x) lo = mid + 1
    else hi = mid
  }
  return lo
}

function resample(xy: Float64Array, t: Float64Array, n: number): CleanFrames {
  const step = 1 / TARGET_FPS
  const stop = t[n - 1] + 1e-9
  const m = Math.max(0, Math.ceil((stop - t[0]) / step))
  // numpy.arange: the first two values, then start + k * (second - first)
  const tNew = new Float64Array(m)
  const delta = t[0] + step - t[0]
  for (let k = 0; k < m; k++) tNew[k] = k === 1 ? t[0] + step : t[0] + k * delta
  const out = new Float64Array(m * N_JOINTS * 2).fill(Number.NaN)
  for (let j = 0; j < N_JOINTS; j++) {
    const idx: number[] = []
    for (let i = 0; i < n; i++) if (finiteJoint(xy, j, i)) idx.push(i)
    if (idx.length < 2) continue
    const tv = idx.map((i) => t[i])
    for (let k = 0; k < m; k++) {
      const s = Math.min(Math.max(searchRight(tv, tNew[k]), 1), tv.length - 1)
      const t0 = tv[s - 1], t1 = tv[s], gap = t1 - t0
      if (!(tNew[k] >= tv[0] && tNew[k] <= tv[tv.length - 1] && gap <= MAX_GAP_S + 1e-9)) continue
      const w = gap > 0 ? (tNew[k] - t0) / gap : 0
      for (const d of [0, 1]) out[at(j, d, k)] = xy[at(j, d, idx[s - 1])] * (1 - w) + xy[at(j, d, idx[s])] * w
    }
  }
  return { xy: out, t: tNew, n: m }
}

function oneEuro(xy: Float64Array, n: number) {
  const dt = 1 / TARGET_FPS
  const alpha = (cutoff: number) => 1.0 / (1.0 + 1.0 / (2 * Math.PI * cutoff) / dt)
  const aD = alpha(ONE_EURO.dCutoff)
  const width = N_JOINTS * 2
  const prev = xy.slice(0, width)
  const dPrev = new Float64Array(width)
  for (let i = 1; i < n; i++) {
    for (let c = 0; c < width; c++) {
      const x = xy[i * width + c]
      const ok = Number.isFinite(x) && Number.isFinite(prev[c])
      const dx = ok ? (x - prev[c]) / dt : 0
      const dHat = aD * dx + (1 - aD) * dPrev[c]
      const a = alpha(ONE_EURO.minCutoff + ONE_EURO.beta * Math.abs(dHat))
      const xHat = ok ? a * x + (1 - a) * prev[c] : x
      xy[i * width + c] = xHat
      prev[c] = xHat
      dPrev[c] = ok ? dHat : 0
    }
  }
}

/** The whole cleaning of one recording (one set, as the app sees it). `usualTorso`: the person's usual torso in
 *  the same units (the pipeline takes the median over their recordings; the app has this session only).
 *  null when no frame has shoulders and hips. */
export function cleanVideo(raw: RawFrames, usualTorso: number | null,
  trace?: (stage: string, xy: Float64Array, t: Float64Array) => void): CleanFrames | null {
  let n = raw.t.length
  let xy: Float64Array = Float64Array.from(raw.xy)
  let conf: Float64Array = Float64Array.from(raw.conf)
  let t: Float64Array = Float64Array.from(raw.t)

  const rawTorso = torsoLength(xy, n)
  if (Number.isFinite(rawTorso) && rawTorso > 0) fixSwaps(xy, conf, n, SWAP_MIN_JUMP * rawTorso)
  trace?.('swap', xy, t)
  for (let i = 0; i < n; i++) for (let j = 0; j < N_JOINTS; j++) if (conf[i * N_JOINTS + j] < MIN_CONF) setMissing(xy, j, i)
  trace?.('lowconf', xy, t)
  const wrong = wrongBodyFrames(xy, n, usualTorso)
  for (let i = 0; i < n; i++) if (wrong[i]) for (let j = 0; j < N_JOINTS; j++) setMissing(xy, j, i)
  trace?.('wrong', xy, t)

  const torso = torsoLength(xy, n)
  if (!Number.isFinite(torso) || torso <= 0) return null
  const keep: number[] = []
  for (let i = 0; i < n; i++) if (i === 0 || t[i] - t[i - 1] > 0) keep.push(i)
  if (keep.length < n) {
    xy = pick(xy, keep, N_JOINTS * 2)
    conf = pick(conf, keep, N_JOINTS)
    t = Float64Array.from(keep, (i) => t[i])
    n = keep.length
  }
  removeSpikes(xy, t, n, SPIKE_TORSO * torso)
  trace?.('spikes', xy, t)

  const good: number[] = []
  for (let i = 0; i < n; i++) if (CORE.every((j) => finiteJoint(xy, j, i))) good.push(i)
  if (good.length < 2) return null
  const a = good[0], b = good[good.length - 1] + 1
  const trimmed = Array.from({ length: b - a }, (_, k) => a + k)
  const clean = resample(pick(xy, trimmed, N_JOINTS * 2), Float64Array.from(trimmed, (i) => t[i]), b - a)
  let anyCore = false
  for (let i = 0; i < clean.n && !anyCore; i++) anyCore = CORE.every((j) => finiteJoint(clean.xy, j, i))
  if (!anyCore) return null
  trace?.('resample', clean.xy, clean.t)

  const midHip = (d: number) => Float64Array.from({ length: clean.n }, (_, i) => (clean.xy[at(LH, d, i)] + clean.xy[at(RH, d, i)]) / 2)
  const centre = [nanMedian(midHip(0)), nanMedian(midHip(1))]
  for (let k = 0; k < clean.xy.length; k++) clean.xy[k] = (clean.xy[k] - centre[k % 2]) / torso
  trace?.('centre', clean.xy, clean.t)
  oneEuro(clean.xy, clean.n)
  trace?.('euro', clean.xy, clean.t)
  for (let k = 0; k < clean.xy.length; k++) clean.xy[k] = Math.fround(clean.xy[k])
  for (let k = 0; k < clean.n; k++) clean.t[k] = Math.fround(clean.t[k])
  return clean
}

function pick(src: Float64Array, rows: number[], width: number): Float64Array {
  const out = new Float64Array(rows.length * width)
  rows.forEach((r, k) => out.set(src.subarray(r * width, r * width + width), k * width))
  return out
}

/** Frames a..b (inclusive) of cleaned frames. */
export function slice(c: CleanFrames, a: number, b: number): CleanFrames {
  return { xy: c.xy.slice(a * N_JOINTS * 2, (b + 1) * N_JOINTS * 2), t: c.t.slice(a, b + 1), n: b - a + 1 }
}

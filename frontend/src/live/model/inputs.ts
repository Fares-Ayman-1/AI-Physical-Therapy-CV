// The inputs of models B (recognition-2.0) and E (confidence-2.0) for one finished rep, ported from Python:
//   joints65 / jointWindow   models/deep/joints.py prepare() and the centred 60-frame window of the ST-GCN
//   frameChannels            models/deep/sequences.py prepare(): the 32 frame channels
//   resample64               sequences.shorten("whole") + augment.sample(train=False): 64 frames
//   treesWindow              models/recognition/windows.py: the centred 60 frames for the LightGBM summaries
// (the windows and the resampling are spelled out in models/export/advanced.py). Checked against Python in
// inputs.test.ts.

import { N_JOINTS, type CleanFrames } from './clean'
import { FRAME_FEATURES, MIN_LIMB_RATIO } from './features'

const f = Math.fround
const FPS = 30
const SPEED_SCALE = 3
export const WINDOW = 60
export const OUT_A = 64
const MAX_LEN = 256
const ANGLE_NAMES = FRAME_FEATURES.slice(0, 8)
const OTHER_NAMES = ['trunk_tilt_left', 'trunk_tilt_right', 'trunk_tilt_mid', 'trunk_lean', 'shoulder_line_tilt',
  'hip_line_tilt', 'shoulder_width', 'hip_width']

/** numpy's interp(idx, idx[ok], x[ok]) over every column of rows [T][C], in place: missing values are filled by
 *  straight lines in time; before the first and after the last value, that value holds; a column with no value
 *  stays NaN. */
function fillTime(rows: number[][]): void {
  const n = rows.length
  if (!n) return
  for (let j = 0; j < rows[0].length; j++) {
    const ok: number[] = []
    for (let i = 0; i < n; i++) if (Number.isFinite(rows[i][j])) ok.push(i)
    if (!ok.length || ok.length === n) continue
    let k = 0
    for (let i = 0; i < n; i++) {
      if (i <= ok[0]) rows[i][j] = rows[ok[0]][j]
      else if (i >= ok[ok.length - 1]) rows[i][j] = rows[ok[ok.length - 1]][j]
      else {
        while (ok[k + 1] < i) k++
        const a = ok[k], b = ok[k + 1]
        if (i === a || i === b) continue
        const w = (i - a) / (b - a)
        rows[i][j] = rows[a][j] + w * (rows[b][j] - rows[a][j])
      }
    }
  }
}

/** [T][65]: x, y of the 13 joints, their speeds / 3 (torso lengths per second), and a "not seen" mask; channel =
 *  kind x 13 + joint (models/deep/joints.py). */
export function joints65(c: CleanFrames): number[][] {
  const n = c.n
  const missing: boolean[][] = []
  const flat: number[][] = []
  for (let i = 0; i < n; i++) {
    const row: number[] = []
    const m: boolean[] = []
    for (let j = 0; j < N_JOINTS; j++) {
      const x = c.xy[(i * N_JOINTS + j) * 2], y = c.xy[(i * N_JOINTS + j) * 2 + 1]
      const gone = !(Number.isFinite(x) && Number.isFinite(y))
      m.push(gone)
      row.push(gone ? Number.NaN : x, gone ? Number.NaN : y)
    }
    missing.push(m)
    flat.push(row)
  }
  fillTime(flat)
  for (const row of flat) for (let j = 0; j < row.length; j++) if (!Number.isFinite(row[j])) row[j] = 0
  const out: number[][] = []
  for (let i = 0; i < n; i++) {
    const row = new Array<number>(5 * N_JOINTS)
    const k = n > 1 ? (i === 0 ? 1 : i) : 0
    for (let j = 0; j < N_JOINTS; j++) {
      row[j] = f(flat[i][2 * j])
      row[N_JOINTS + j] = f(flat[i][2 * j + 1])
      row[2 * N_JOINTS + j] = n > 1 ? f(((flat[k][2 * j] - flat[k - 1][2 * j]) * FPS) / SPEED_SCALE) : 0
      row[3 * N_JOINTS + j] = n > 1 ? f(((flat[k][2 * j + 1] - flat[k - 1][2 * j + 1]) * FPS) / SPEED_SCALE) : 0
      row[4 * N_JOINTS + j] = missing[i][j] ? 1 : 0
    }
    out.push(row)
  }
  return out
}

/** [T][C] -> [C][60] at frames floor((T - 60) / 2) + 0..59, clamped to the first and last frame. */
export function jointWindow(seq: number[][]): number[][] {
  const n = seq.length
  const start = Math.floor((n - WINDOW) / 2)
  const idx = Array.from({ length: WINDOW }, (_, k) => Math.min(n - 1, Math.max(0, start + k)))
  return seq[0].map((_, ch) => idx.map((i) => seq[i][ch]))
}

/** [T][24] frame features (in the order of FRAME_FEATURES) -> [T][32]: the 8 angles (unreliable = missing, filled
 *  in time), the 8 trunk channels, the 8 angle speeds (degrees per second) and the 8 "was missing" masks. */
export function frameChannels(feats: number[][]): number[][] {
  const col = (name: string) => FRAME_FEATURES.indexOf(name)
  const ia = ANGLE_NAMES.map(col), ir = ANGLE_NAMES.map((a) => col(`${a}_reliability`)), io = OTHER_NAMES.map(col)
  const masks: number[][] = []
  const values: number[][] = feats.map((row) => {
    const m = ia.map((a, k) => (!Number.isFinite(row[a]) || !(row[ir[k]] >= MIN_LIMB_RATIO) ? 1 : 0))
    masks.push(m)
    return [...ia.map((a, k) => (m[k] ? Number.NaN : row[a])), ...io.map((o) => row[o])]
  })
  fillTime(values)
  const n = values.length
  return values.map((v, i) => {
    const k = n > 1 ? (i === 0 ? 1 : i) : 0
    const speed = v.slice(0, 8).map((_, a) => (n > 1 ? (values[k][a] - values[k - 1][a]) * FPS : 0))
    return [...v, ...speed, ...masks[i]].map(f)
  })
}

/** torch.linspace(0, 1, steps) in float32 (it counts from both ends). */
function linspace01(steps: number): number[] {
  const step = f(1 / (steps - 1))
  const half = Math.floor(steps / 2)
  return Array.from({ length: steps }, (_, i) => (i < half ? f(f(step * i)) : f(1 - f(step * (steps - 1 - i)))))
}

/** numpy's interp at new times for one column (float64), as sequences.shorten does for long reps. */
function interpColumn(tOld: number[], y: number[], tNew: number[]): number[] {
  let k = 0
  return tNew.map((t) => {
    while (k < tOld.length - 2 && tOld[k + 1] < t) k++
    const a = tOld[k], b = tOld[k + 1]
    if (t <= a) return y[k]
    if (t >= b) return y[k + 1]
    return y[k] + ((t - a) / (b - a)) * (y[k + 1] - y[k])
  })
}

/** [T][32] -> [32][64] float32: a rep longer than 256 frames resampled to 256 first, then 64 positions
 *  linspace(0, 1, 64) x (n - 1) with linear interpolation (models/deep/augment.py, whole reps). */
export function resample64(seq: number[][]): number[][] {
  let x = seq
  if (x.length > MAX_LEN) {
    const tOld = Array.from({ length: x.length }, (_, i) => i / (x.length - 1))
    const tNew = Array.from({ length: MAX_LEN }, (_, i) => i / (MAX_LEN - 1))
    const cols = x[0].map((_, j) => interpColumn(tOld, x.map((r) => r[j]), tNew).map(f))
    x = tNew.map((_, i) => cols.map((c) => c[i]))
  }
  const n = x.length
  const last = f(n - 1)
  const pos = linspace01(OUT_A).map((p) => Math.min(Math.max(0, f(p * last)), last))
  return x[0].map((_, ch) => pos.map((p) => {
    const i0 = Math.floor(p)
    const i1 = Math.min(i0 + 1, n - 1)
    const w = f(p - i0)
    return f(f(x[i0][ch] * f(1 - w)) + f(x[i1][ch] * w))
  }))
}

/** The rows of the centred 60-frame window (windows.py cut): a shorter rep padded with (60 - n) // 2 copies of its
 *  first frame before and copies of its last frame after; and the window's times 0, 1/30, ... s. */
export function treesWindow(feats: number[][]): { rows: number[][]; t: Float64Array } {
  const n = feats.length
  let rows: number[][]
  if (n >= WINDOW) {
    const s = Math.max(0, Math.floor((n - WINDOW) / 2))
    rows = feats.slice(s, s + WINDOW)
  } else {
    const before = Math.floor((WINDOW - n) / 2)
    rows = [...Array(before).fill(feats[0]), ...feats, ...Array(WINDOW - n - before).fill(feats[n - 1])]
  }
  return { rows, t: Float64Array.from({ length: WINDOW }, (_, i) => i / FPS) }
}

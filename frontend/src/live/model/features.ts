// Port of data_pipeline/features.py: the 24 numbers per frame and the 184 summary numbers per rep that the AI
// models read. The pipeline computes the per-frame numbers in 32-bit floats (its joints are float32), so every
// step here is rounded with Math.fround the same way; the summaries are in 64-bit floats, as in Python.
import type { CleanFrames } from './clean'
import { J, N_JOINTS, nanQuantile } from './clean'

const f = Math.fround
const DEG = f(180 / Math.PI) // numpy's float32 rad2deg multiplies by (float)(180 / pi)
export const MIN_LIMB_RATIO = 0.4
const VIDEO_REF_PCT = 0.95
const ANGLES: Record<string, [string, string, string]> = {
  elbow: ['shoulder', 'elbow', 'wrist'],
  shoulder: ['hip', 'shoulder', 'elbow'],
  hip: ['shoulder', 'hip', 'knee'],
  knee: ['hip', 'knee', 'ankle'],
}
const SIDES = ['left', 'right'] as const
const STATS = ['start', 'end', 'min', 'max', 'range', 'mean', 'std', 'max_change', 'speed_p95', 't_min', 't_max']

type Vec = [number, number]
const jointOf = (name: string) => J[name as keyof typeof J]

/** Every limb an angle uses, plus the shoulder and hip lines: name -> [joint, joint]. */
export function limbs(): Record<string, [number, number]> {
  const out: Record<string, [number, number]> = {}
  for (const [, [a, b, c]] of Object.entries(ANGLES)) {
    for (const s of SIDES) {
      out[`${s}_${b}_${a}`] = [jointOf(`${s}_${b}`), jointOf(`${s}_${a}`)]
      out[`${s}_${b}_${c}`] = [jointOf(`${s}_${b}`), jointOf(`${s}_${c}`)]
    }
  }
  out.shoulder_line = [J.left_shoulder, J.right_shoulder]
  out.hip_line = [J.left_hip, J.right_hip]
  return out
}

// ---------------------------------------------------------------- float32 geometry (numpy on float32 arrays)
const sub = (a: Vec, b: Vec): Vec => [f(a[0] - b[0]), f(a[1] - b[1])]
const norm = (v: Vec) => f(Math.sqrt(f(f(v[0] * v[0]) + f(v[1] * v[1]))))
const clip1 = (x: number) => (x < -1 ? -1 : x > 1 ? 1 : x)
const degrees = (rad: number) => f(rad * DEG)

function jointAngle(a: Vec, b: Vec, c: Vec): number {
  const ba = sub(a, b), bc = sub(c, b)
  const denom = f(norm(ba) * norm(bc))
  if (!(denom >= 1e-6)) return Number.NaN // also NaN when a point is missing
  const cos = f(f(f(ba[0] * bc[0]) + f(ba[1] * bc[1])) / denom)
  return degrees(f(Math.acos(clip1(cos))))
}

function tiltFromVertical(bottom: Vec, top: Vec): number {
  const v = sub(top, bottom)
  const n = norm(v)
  if (!(n >= 1e-6)) return Number.NaN
  return degrees(f(Math.acos(clip1(f(v[1] / n)))))
}

const signedFromUp = (v: Vec) => degrees(f(Math.atan2(v[0], v[1])))
const signedFromRight = (v: Vec) => degrees(f(Math.atan2(v[1], v[0])))
const mid = (a: Vec, b: Vec): Vec => [f(f(a[0] + b[0]) / 2), f(f(a[1] + b[1]) / 2)]

// ---------------------------------------------------------------- reference lengths and frame features
function point(c: CleanFrames, i: number, j: number): Vec {
  const k = (i * N_JOINTS + j) * 2
  return [c.xy[k], c.xy[k + 1]]
}

/** Every limb's real length for video: its 95th-percentile 2D length over the given reps (the pipeline uses all
 *  reps of the set in this camera view). */
export function referenceLengths(reps: CleanFrames[]): Record<string, number> {
  const out: Record<string, number> = {}
  for (const [name, [a, b]] of Object.entries(limbs())) {
    const values: number[] = []
    for (const r of reps) for (let i = 0; i < r.n; i++) values.push(norm(sub(point(r, i, a), point(r, i, b))))
    out[name] = f(nanQuantile(values, VIDEO_REF_PCT))
  }
  return out
}

export const FRAME_FEATURES = [
  ...Object.keys(ANGLES).flatMap((a) => SIDES.map((s) => `${a}_${s}`)),
  ...Object.keys(ANGLES).flatMap((a) => SIDES.map((s) => `${a}_${s}_reliability`)),
  'trunk_tilt_left', 'trunk_tilt_right', 'trunk_tilt_mid', 'trunk_lean', 'shoulder_line_tilt', 'hip_line_tilt',
  'shoulder_width', 'hip_width',
]

/** [n frames][24] in the order of FRAME_FEATURES (data_pipeline.features.frame_features). */
export function frameFeatures(c: CleanFrames, ref: Record<string, number>): number[][] {
  const lb = limbs()
  const rows: number[][] = []
  for (let i = 0; i < c.n; i++) {
    const g = (name: string) => point(c, i, jointOf(name))
    const ratio: Record<string, number> = {}
    for (const [name, [a, b]] of Object.entries(lb)) {
      const r = ref[name]
      ratio[name] = r && Number.isFinite(r) && r > 0 ? f(norm(sub(point(c, i, a), point(c, i, b))) / r) : Number.NaN
    }
    const row: number[] = []
    for (const [, [a, b, cc]] of Object.entries(ANGLES)) {
      for (const s of SIDES) row.push(jointAngle(g(`${s}_${a}`), g(`${s}_${b}`), g(`${s}_${cc}`)))
    }
    for (const [, [a, b, cc]] of Object.entries(ANGLES)) {
      for (const s of SIDES) {
        const x = ratio[`${s}_${b}_${a}`], y = ratio[`${s}_${b}_${cc}`]
        row.push(Number.isNaN(x) || Number.isNaN(y) ? Number.NaN : Math.min(x, y))
      }
    }
    for (const s of SIDES) row.push(tiltFromVertical(g(`${s}_hip`), g(`${s}_shoulder`)))
    const sh = mid(g('left_shoulder'), g('right_shoulder')), hip = mid(g('left_hip'), g('right_hip'))
    row.push(tiltFromVertical(hip, sh))
    row.push(signedFromUp(sub(sh, hip)))
    row.push(signedFromRight(sub(g('left_shoulder'), g('right_shoulder'))))
    row.push(signedFromRight(sub(g('left_hip'), g('right_hip'))))
    row.push(ratio.shoulder_line, ratio.hip_line)
    rows.push(row)
  }
  return rows
}

// ---------------------------------------------------------------- summaries over one rep
/** Python's round(x, 4): the exact value rounded half to even. */
export function round4(x: number): number {
  const exact = x.toFixed(20)
  const dot = exact.indexOf('.')
  const tie = exact[dot + 5] === '5' && /^0*$/.test(exact.slice(dot + 6))
  if (!tie) return Number(x.toFixed(4))
  const down = Number(exact.slice(0, dot + 5))
  const lastDigit = Number(exact[dot + 4])
  return lastDigit % 2 === 0 ? down : Number((down + 1e-4).toFixed(4))
}

/** numpy's pairwise sum (what mean and std use for float64 arrays). */
function pairwiseSum(v: number[], lo = 0, hi = v.length): number {
  const n = hi - lo
  if (n < 8) {
    let s = 0
    for (let i = lo; i < hi; i++) s += v[i]
    return s
  }
  if (n <= 128) {
    const r = [0, 0, 0, 0, 0, 0, 0, 0]
    let i = lo
    for (; i + 8 <= hi; i += 8) for (let k = 0; k < 8; k++) r[k] += v[i + k]
    let s = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]))
    for (; i < hi; i++) s += v[i]
    return s
  }
  let half = Math.floor(n / 2)
  half -= half % 8
  return pairwiseSum(v, lo, lo + half) + pairwiseSum(v, lo + half, hi)
}

/** The summary numbers of every feature over one rep (data_pipeline.features.summarize). `t` in seconds. */
export function summarize(feats: number[][], t: ArrayLike<number>): Record<string, number> {
  const out: Record<string, number> = {}
  const n = feats.length
  const duration = n > 1 ? t[n - 1] - t[0] : 0
  FRAME_FEATURES.forEach((name, col) => {
    if (name.endsWith('_reliability')) return
    const x = feats.map((r) => r[col])
    const relCol = FRAME_FEATURES.indexOf(`${name}_reliability`)
    if (relCol >= 0) {
      const ok = feats.map((r) => Number.isFinite(r[relCol]) && r[relCol] >= MIN_LIMB_RATIO)
      out[`${name}__reliable_share`] = n ? round4(ok.filter(Boolean).length / n) : Number.NaN
      ok.forEach((good, i) => {
        if (!good) x[i] = Number.NaN
      })
    }
    const good = x.map((v, i) => (Number.isFinite(v) ? i : -1)).filter((i) => i >= 0)
    if (!good.length) {
      for (const s of STATS) out[`${name}__${s}`] = Number.NaN
      return
    }
    const v = good.map((i) => x[i])
    const start = v[0]
    let lo = 0, hi = 0
    v.forEach((val, i) => {
      if (val < v[lo]) lo = i
      if (val > v[hi]) hi = i
    })
    const mean = pairwiseSum(v) / v.length
    const speed: number[] = []
    for (let i = 0; i + 1 < n; i++) {
      const d = (x[i + 1] - x[i]) / (t[i + 1] - t[i])
      if (Number.isFinite(d)) speed.push(Math.abs(d))
    }
    out[`${name}__start`] = start
    out[`${name}__end`] = v[v.length - 1]
    out[`${name}__min`] = v[lo]
    out[`${name}__max`] = v[hi]
    out[`${name}__range`] = v[hi] - v[lo]
    out[`${name}__mean`] = mean
    out[`${name}__std`] = Math.sqrt(pairwiseSum(v.map((a) => (a - mean) * (a - mean))) / v.length)
    out[`${name}__max_change`] = Math.max(...v.map((a) => Math.abs(a - start)))
    out[`${name}__speed_p95`] = speed.length ? nanQuantile(speed, 0.95) : Number.NaN
    out[`${name}__t_min`] = duration ? (t[good[lo]] - t[0]) / duration : Number.NaN
    out[`${name}__t_max`] = duration ? (t[good[hi]] - t[0]) / duration : Number.NaN
  })
  return out
}

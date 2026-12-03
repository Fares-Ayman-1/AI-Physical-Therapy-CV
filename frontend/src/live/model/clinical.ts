// Model D (clinical-1.0) in the browser: KIMORE's clinical score (10 to 50, higher = better) for a session of a
// mini squat or a shoulder raise, worked out once at the end of the session and shown to the physiotherapist only,
// as a trial. Its numbers come from the reps' summaries: the set numbers of models/clinical/sets.py, over the
// session's reps in groups of 5 (KIMORE's sets have about 5 reps); the session score is the mean of its groups.
// The files come from models/export/clinical.py. Weak spots (final test, models/reports/phase10_final.md): on squats
// it was no better than KIMORE's average score; on phone video it ranked sets the wrong way.
import { BUNDLE, type Session } from './quality'
import { serialSession } from './serial'

const BASE = `/models/${BUNDLE}/clinical`
export const SET_SIZE = 5
const MIN_SET = 3

export type Spec = {
  model_version: string
  inputs: { names: string[] }
  kimore_exercises: string[]
  app_to_kimore: Record<string, string>
  moving_signals: Record<string, string[]>
}
/** What model D reads of one rep: its summaries and its length. */
export type Rep = { summary: Record<string, number | null>; durationS: number }

const num = (v: number | null | undefined) => (v === null || v === undefined ? Number.NaN : v)

function nanMean(xs: number[]): number {
  const ok = xs.filter(Number.isFinite)
  return ok.length ? ok.reduce((a, b) => a + b, 0) / ok.length : Number.NaN
}

/** pandas' std (ddof 1, missing values skipped): NaN with fewer than 2 values. */
function nanStd(xs: number[]): number {
  const ok = xs.filter(Number.isFinite)
  if (ok.length < 2) return Number.NaN
  const m = ok.reduce((a, b) => a + b, 0) / ok.length
  return Math.sqrt(ok.reduce((a, b) => a + (b - m) ** 2, 0) / (ok.length - 1))
}

/** The model's inputs for one set of reps of a KIMORE exercise (sets.set_features + the exercise one-hot). */
export function setInput(spec: Spec, reps: Rep[], kimore: string): Float64Array {
  const moving = spec.moving_signals[kimore]
  const movingRange = reps.map((r) => nanMean(moving.map((s) => num(r.summary[`${s}__range`]))))
  const durations = reps.map((r) => r.durationS)
  const dMean = nanMean(durations)
  const mMean = nanMean(movingRange)
  const finite = (v: number) => (Number.isFinite(v) ? v : Number.NaN)
  const extra: Record<string, number> = {
    n_reps: reps.length,
    duration_mean: dMean,
    duration_cv: finite(nanStd(durations) / dMean),
    moving_range_mean: mMean,
    moving_range_cv: finite(nanStd(movingRange) / Math.abs(mMean)),
  }
  return Float64Array.from(spec.inputs.names, (name) => {
    if (name.startsWith('exercise_')) return name === `exercise_${kimore}` ? 1 : 0
    if (name in extra) return extra[name]
    const cut = name.lastIndexOf('__')
    const col = name.slice(0, cut), stat = name.slice(cut + 2)
    const values = reps.map((r) => num(r.summary[col]))
    if (stat === 'mean') return nanMean(values)
    if (stat === 'std') return nanStd(values)
    throw new Error(`model input ${name} is not computed`)
  })
}

/** The session's reps in order, in groups of SET_SIZE; a last group of MIN_SET or more counts. */
export function groups<T>(reps: T[]): T[][] {
  const out: T[][] = []
  for (let a = 0; a < reps.length; a += SET_SIZE) {
    const g = reps.slice(a, a + SET_SIZE)
    if (g.length >= MIN_SET) out.push(g)
  }
  return out
}

type Tensor = (data: Float64Array, dims: number[]) => unknown

export class ClinicalModel {
  readonly version: string
  private readonly spec: Spec
  private readonly session: Session
  private readonly tensor: Tensor

  constructor(spec: Spec, session: Session, tensor: Tensor) {
    this.spec = spec
    this.version = spec.model_version
    this.session = session
    this.tensor = tensor
  }

  /** The app exercises the model can score (mini squat, shoulder abduction, forward arm raise). */
  knows(exerciseCode: string): boolean {
    return exerciseCode in this.spec.app_to_kimore
  }

  /** TS for the given model inputs (one row per set). */
  async scores(rows: Float64Array[]): Promise<number[]> {
    const width = this.spec.inputs.names.length
    const data = new Float64Array(rows.length * width)
    rows.forEach((r, i) => data.set(r, i * width))
    const out = await this.session.run({ x: this.tensor(data, [rows.length, width]) })
    return Array.from(out.ts.data, Number)
  }

  /** The session's clinical score, 10-50 with one decimal; null for another exercise or too few reps. */
  async sessionScore(exerciseCode: string, reps: Rep[]): Promise<number | null> {
    const kimore = this.spec.app_to_kimore[exerciseCode]
    const sets = groups(reps)
    if (!kimore || !sets.length) return null
    const ts = await this.scores(sets.map((g) => setInput(this.spec, g, kimore)))
    const mean = ts.reduce((a, b) => a + b, 0) / ts.length
    return Number.isFinite(mean) ? Math.round(Math.min(50, Math.max(0, mean)) * 10) / 10 : null
  }
}

let shared: Promise<ClinicalModel> | null = null

/** Loaded once per visit (0.4 MB). */
export function getClinicalModel(): Promise<ClinicalModel> {
  shared ??= load().catch((e) => {
    shared = null
    throw e
  })
  return shared
}

async function load(): Promise<ClinicalModel> {
  const ort = await import('onnxruntime-web/wasm')
  ort.env.wasm.wasmPaths = `/ort/${ort.env.versions.web}/`
  ort.env.wasm.numThreads = 1
  const [spec, bytes] = await Promise.all([
    fetch(`${BASE}/model.json`).then((r) => (r.ok ? (r.json() as Promise<Spec>) : Promise.reject(new Error(`model.json ${r.status}`)))),
    fetch(`${BASE}/model.onnx`).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`model.onnx ${r.status}`)))),
  ])
  const session = await ort.InferenceSession.create(new Uint8Array(bytes), { executionProviders: ['wasm'] })
  return new ClinicalModel(spec, serialSession(session as unknown as Session),
                           (data, dims) => new ort.Tensor('float64', data, dims))
}

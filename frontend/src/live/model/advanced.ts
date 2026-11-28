// Models B (exercise recognition, recognition-2.0) and E (movement confidence, confidence-2.0) in the browser, on
// this device only, once per finished rep. Phase 11 decision: their answers are saved for the physiotherapist's
// session report only; the patient sees no warning and the abnormal-movement alert stays off (on phone videos B
// recognised 66 % of abduction reps and E's alert fired on 44 % of sessions, models/reports/phase10_final.md).
// The files come from models/export/advanced.py (bundle BUNDLE).
import { summarize } from './features'
import { frameChannels, joints65, jointWindow, OUT_A, resample64, treesWindow, WINDOW } from './inputs'
import { BUNDLE, type QualityModel, type Session } from './quality'
import type { RepFeatures } from './recorder'
import { serialSession } from './serial'

const BASE = `/models/${BUNDLE}`
type Tensor = (type: 'float32' | 'float64', data: Float32Array | Float64Array, dims: number[]) => unknown

type RecognitionSpec = {
  model_version: string
  classes: string[]
  files: { 'trees.onnx': { inputs: { names: string[] } } }
}

export type Recognised = { exercise: string; p: number }

export class RecognitionModel {
  readonly version: string
  readonly classes: string[]
  private readonly names: string[]
  private readonly trees: Session
  private readonly stgcn: Session
  private readonly tensor: Tensor

  constructor(spec: RecognitionSpec, trees: Session, stgcn: Session, tensor: Tensor) {
    this.version = spec.model_version
    this.classes = spec.classes
    this.names = spec.files['trees.onnx'].inputs.names
    this.trees = trees
    this.stgcn = stgcn
    this.tensor = tensor
  }

  /** The trees' input: the summaries of the rep's centred 60 frames, in the model's order. */
  treesInput(feats: number[][]): Float64Array {
    const w = treesWindow(feats)
    const s = summarize(w.rows, w.t)
    return Float64Array.from(this.names, (n) => {
      if (!(n in s)) throw new Error(`model input ${n} is not computed`)
      return s[n]
    })
  }

  /** The calibrated probabilities of the classes, for a trees input and a [65][60] joint window. */
  async probabilities(x: Float64Array, joints: number[][]): Promise<number[]> {
    const t = await this.trees.run({ x: this.tensor('float64', x, [1, x.length]) })
    const pTrees = Float32Array.from(t.probabilities.data)
    const j = Float32Array.from(joints.flat())
    const out = await this.stgcn.run({ joints: this.tensor('float32', j, [1, joints.length, WINDOW]),
                                       p_trees: this.tensor('float32', pTrees, [1, pTrees.length]) })
    return Array.from(out.probabilities_calibrated.data, Number)
  }

  /** The exercise the rep looks like (one of `classes`) and its probability; null without frames. */
  async recognise(rep: RepFeatures): Promise<Recognised | null> {
    if (!rep.feats?.length || !rep.frames) return null
    const p = await this.probabilities(this.treesInput(rep.feats), jointWindow(joints65(rep.frames)))
    if (!p.every(Number.isFinite)) return null
    const k = p.indexOf(Math.max(...p))
    return { exercise: this.classes[k], p: p[k] }
  }
}

type ConfidenceSpec = { model_version: string }

export class ConfidenceModel {
  readonly version: string
  private readonly session: Session
  private readonly tensor: Tensor

  constructor(spec: ConfidenceSpec, session: Session, tensor: Tensor) {
    this.version = spec.model_version
    this.session = session
    this.tensor = tensor
  }

  /** Confidence 0-1 for model A's input vector x and a [32][64] sequence. */
  async confidenceOf(x: Float64Array, seq: number[][]): Promise<number> {
    const out = await this.session.run({ x: this.tensor('float64', x, [1, x.length]),
                                         seq: this.tensor('float32', Float32Array.from(seq.flat()), [1, seq.length, OUT_A]) })
    return Number(out.confidence.data[0])
  }

  /** How normal the rep looks for the planned exercise, 0-1 (3 decimals); null when it cannot be judged. */
  async confidence(rep: RepFeatures, quality: QualityModel, exerciseCode: string,
                   cameraView: 'front' | 'side'): Promise<number | null> {
    const x = quality.input(rep, exerciseCode, cameraView)
    if (!x || !rep.feats?.length) return null
    const c = await this.confidenceOf(x, resample64(frameChannels(rep.feats)))
    return Number.isFinite(c) ? Math.round(c * 1000) / 1000 : null
  }
}

// ---------------------------------------------------------------- loading (once per visit)
async function runtime() {
  const ort = await import('onnxruntime-web/wasm')
  ort.env.wasm.wasmPaths = `/ort/${ort.env.versions.web}/` // vite.config.ts serves them there
  ort.env.wasm.numThreads = 1
  const tensor: Tensor = (type, data, dims) => new ort.Tensor(type, data, dims)
  const session = async (path: string) => {
    const r = await fetch(`${BASE}/${path}`)
    if (!r.ok) throw new Error(`${path} ${r.status}`)
    const s = await ort.InferenceSession.create(new Uint8Array(await r.arrayBuffer()), { executionProviders: ['wasm'] })
    return serialSession(s as unknown as Session)
  }
  const json = async <T>(path: string) => {
    const r = await fetch(`${BASE}/${path}`)
    if (!r.ok) throw new Error(`${path} ${r.status}`)
    return (await r.json()) as T
  }
  return { tensor, session, json }
}

function once<T>(make: () => Promise<T>): () => Promise<T> {
  let shared: Promise<T> | null = null
  return () => {
    shared ??= make().catch((e) => {
      shared = null // a failure lets the next call try again
      throw e
    })
    return shared
  }
}

/** Model B (11 MB, 7 MB compressed; cached by the browser). */
export const getRecognitionModel = once(async () => {
  const rt = await runtime()
  const [spec, trees, stgcn] = await Promise.all([rt.json<RecognitionSpec>('recognition/model.json'),
    rt.session('recognition/trees.onnx'), rt.session('recognition/stgcn.onnx')])
  return new RecognitionModel(spec, trees, stgcn, rt.tensor)
})

/** Model E (2 MB). */
export const getConfidenceModel = once(async () => {
  const rt = await runtime()
  const [spec, session] = await Promise.all([rt.json<ConfidenceSpec>('confidence/model.json'),
    rt.session('confidence/model.onnx')])
  return new ConfidenceModel(spec, session, rt.tensor)
})

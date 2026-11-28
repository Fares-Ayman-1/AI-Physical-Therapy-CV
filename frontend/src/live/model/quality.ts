// Model A (rep quality) in the browser: an ONNX file run by onnxruntime-web, on this device only. It reads one
// finished rep's summary numbers (recorder.ts) and gives P(the rep is incorrect), calibrated; the app saves
// 100 x (1 - P) as the rep's quality. Version 1 fills only the quality: whether a rep is correct still comes from
// the mistake rules (docs/models/08 §4, item 4). The files come from models/export/bundle.py
// (copied unchanged into bundle BUNDLE by models/export/advanced.py).
import type { RepFeatures } from './recorder'
import { serialSession } from './serial'

export const BUNDLE = 'models-2026-11-28'
const BASE = `/models/${BUNDLE}/quality`

/** The app's exercise codes -> the exercise names the model was trained with. */
export const FAMILY: Record<string, string> = {
  squat: 'squat', sit_to_stand: 'sit_to_stand', shoulder_abduction: 'shoulder_abduction',
  forward_arm_raise: 'shoulder_flexion', elbow_flexion: 'elbow_flexion', knee_extension: 'knee_extension',
}

type Spec = {
  model_version: string
  inputs: { names: string[] }
  decision: { thresholds: Record<string, number> }
}

export type Session = {
  run(feeds: Record<string, unknown>): Promise<Record<string, { data: ArrayLike<number> }>>
}

export class QualityModel {
  readonly version: string
  private readonly spec: Spec
  private readonly session: Session
  private readonly makeTensor: (data: Float64Array, n: number) => unknown

  constructor(spec: Spec, session: Session, makeTensor: (data: Float64Array, n: number) => unknown) {
    this.spec = spec
    this.version = spec.model_version
    this.session = session
    this.makeTensor = makeTensor
  }

  /** null when the model does not know the exercise. */
  input(rep: RepFeatures, exerciseCode: string, cameraView: 'front' | 'side'): Float64Array | null {
    const family = FAMILY[exerciseCode]
    if (!family) return null
    return Float64Array.from(this.spec.inputs.names, (name) => {
      if (name === 'n_frames') return rep.nFrames
      if (name === 'duration_s') return rep.durationS
      if (name.startsWith('family_')) return name === `family_${family}` ? 1 : 0
      if (name.startsWith('cam_')) return name === `cam_${cameraView}` ? 1 : 0
      if (!(name in rep.summary)) throw new Error(`model input ${name} is not computed`)
      return rep.summary[name]
    })
  }

  /** P(incorrect), calibrated, for model inputs made by input(). */
  async pIncorrect(x: Float64Array): Promise<number> {
    const out = await this.session.run({ x: this.makeTensor(x, 1) })
    return Number(out.p_incorrect_calibrated.data[0])
  }

  /** The rep's quality 0-100 (one decimal), or null when the model cannot judge this rep. */
  async quality(rep: RepFeatures, exerciseCode: string, cameraView: 'front' | 'side'): Promise<number | null> {
    const x = this.input(rep, exerciseCode, cameraView)
    if (!x) return null
    const p = await this.pIncorrect(x)
    return Number.isFinite(p) ? Math.round(1000 * (1 - p)) / 10 : null
  }
}

let shared: Promise<QualityModel> | null = null

/** Loaded once per visit (1.3 MB, cached by the browser); a failure lets the next call try again. */
export function getQualityModel(): Promise<QualityModel> {
  shared ??= load().catch((e) => {
    shared = null
    throw e
  })
  return shared
}

async function load(): Promise<QualityModel> {
  const ort = await import('onnxruntime-web/wasm')
  ort.env.wasm.wasmPaths = `/ort/${ort.env.versions.web}/` // vite.config.ts serves them there
  ort.env.wasm.numThreads = 1 // threads need cross-origin isolation, which the app does not turn on
  const [spec, bytes] = await Promise.all([
    fetch(`${BASE}/model.json`).then((r) => (r.ok ? (r.json() as Promise<Spec>) : Promise.reject(new Error(`model.json ${r.status}`)))),
    fetch(`${BASE}/model.onnx`).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`model.onnx ${r.status}`)))),
  ])
  const session = await ort.InferenceSession.create(new Uint8Array(bytes), { executionProviders: ['wasm'] })
  return new QualityModel(spec, serialSession(session as unknown as Session),
                          (data, n) => new ort.Tensor('float64', data, [n, data.length / n]))
}

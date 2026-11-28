// Models B (recognition-2.0) and E (confidence-2.0) in onnxruntime-web give the answers of Python's onnxruntime on
// the export's examples (models/export/advanced.py, which checked those against the Python models).
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

import * as ort from 'onnxruntime-web/wasm'
import { beforeAll, describe, expect, it } from 'vitest'

import { ConfidenceModel, RecognitionModel } from './advanced'
import { BUNDLE } from './quality'

const PUBLIC = join(import.meta.dirname, '../../../public/models', BUNDLE)
const FIX = join(import.meta.dirname, '__fixtures__')
const json = (path: string) => JSON.parse(readFileSync(path, 'utf8'))
const nan = (v: number | null) => (v === null ? Number.NaN : v)
const tensor = (type: 'float32' | 'float64', data: Float32Array | Float64Array, dims: number[]) => new ort.Tensor(type, data, dims)
const session = async (file: string) =>
  (await ort.InferenceSession.create(readFileSync(join(PUBLIC, file)), { executionProviders: ['wasm'] })) as never

let rec: RecognitionModel
let conf: ConfidenceModel

beforeAll(async () => {
  ort.env.wasm.numThreads = 1
  ort.env.wasm.wasmPaths = `${pathToFileURL(join(import.meta.dirname, '../../../node_modules/onnxruntime-web/dist')).href}/`
  rec = new RecognitionModel(json(join(PUBLIC, 'recognition/model.json')), await session('recognition/trees.onnx'),
                             await session('recognition/stgcn.onnx'), tensor)
  conf = new ConfidenceModel(json(join(PUBLIC, 'confidence/model.json')), await session('confidence/model.onnx'), tensor)
})

describe('models B and E in the browser runtime', () => {
  it('B: trees + ST-GCN give Python\'s calibrated probabilities', async () => {
    const ex = json(join(FIX, 'recognition_examples.json'))
    expect(rec.classes).toEqual(['squat', 'sit_to_stand', 'shoulder_abduction', 'shoulder_flexion', 'elbow_flexion',
                                 'knee_extension', 'other'])
    for (const [i, row] of (ex.inputs.trees.x as (number | null)[][]).entries()) {
      const p = await rec.probabilities(Float64Array.from(row, nan), ex.inputs.stgcn.joints[i])
      const want: number[] = ex.outputs.probabilities_calibrated[i]
      p.forEach((v, k) => expect(Math.abs(v - want[k])).toBeLessThan(1e-5))
    }
  })

  it('E: gives Python\'s confidence', async () => {
    const ex = json(join(FIX, 'confidence_examples.json'))
    for (const [i, row] of (ex.inputs.x as (number | null)[][]).entries()) {
      const seq = (ex.inputs.seq[i] as (number | null)[][]).map((r) => r.map(nan))
      const c = await conf.confidenceOf(Float64Array.from(row, nan), seq)
      expect(Math.abs(c - ex.outputs.confidence[i])).toBeLessThan(1e-9)
    }
  })

  it('B: needs the rep\'s frames', async () => {
    expect(await rec.recognise({ summary: {}, nFrames: 0, durationS: 0 })).toBeNull()
  })
})

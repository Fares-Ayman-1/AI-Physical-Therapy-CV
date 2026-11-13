// Model A in onnxruntime-web (WebAssembly, the browser's runtime) gives Python's answers, and the app builds the
// model's input in the order the model expects.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

import * as ort from 'onnxruntime-web/wasm'
import { beforeAll, describe, expect, it } from 'vitest'

import { BUNDLE, QualityModel } from './quality'
import type { RepFeatures } from './recorder'

const PUBLIC = join(import.meta.dirname, '../../../public/models', BUNDLE, 'quality')
const spec = JSON.parse(readFileSync(join(PUBLIC, 'model.json'), 'utf8'))
const examples = JSON.parse(readFileSync(join(import.meta.dirname, '__fixtures__/quality_examples.json'), 'utf8')) as {
  inputs: (number | null)[][]
  outputs: { p_incorrect: number[]; p_incorrect_calibrated: number[] }
}

let model: QualityModel

beforeAll(async () => {
  ort.env.wasm.numThreads = 1
  ort.env.wasm.wasmPaths = `${pathToFileURL(join(import.meta.dirname, '../../../node_modules/onnxruntime-web/dist')).href}/`
  const session = await ort.InferenceSession.create(readFileSync(join(PUBLIC, 'model.onnx')), { executionProviders: ['wasm'] })
  model = new QualityModel(spec, session as never, (data, n) => new ort.Tensor('float64', data, [n, data.length / n]))
})

describe('model A in the browser runtime', () => {
  it('gives the same probabilities as Python', async () => {
    expect(examples.inputs[0]).toHaveLength(spec.inputs.names.length)
    for (const [i, row] of examples.inputs.entries()) {
      const p = await model.pIncorrect(Float64Array.from(row, (v) => (v === null ? Number.NaN : v)))
      expect(Math.abs(p - examples.outputs.p_incorrect_calibrated[i])).toBeLessThan(1e-12)
    }
  })

  it('builds the input in the model order, with the planned exercise and camera view', () => {
    const names: string[] = spec.inputs.names
    const summary = Object.fromEntries(names.filter((n) => n.includes('__')).map((n, i) => [n, i]))
    const rep: RepFeatures = { summary, nFrames: 91, durationS: 3.033 }
    const x = model.input(rep, 'forward_arm_raise', 'side')!
    expect(x).toHaveLength(names.length)
    expect(x[names.indexOf('elbow_left__start')]).toBe(summary.elbow_left__start)
    expect(x[names.indexOf('n_frames')]).toBe(91)
    expect(x[names.indexOf('duration_s')]).toBe(3.033)
    const ones = names.filter((n, i) => (n.startsWith('family_') || n.startsWith('cam_')) && x[i] === 1)
    expect(ones).toEqual(['family_shoulder_flexion', 'cam_side'])
    expect(model.input(rep, 'unknown_exercise', 'side')).toBeNull()
    expect(() => model.input({ ...rep, summary: {} }, 'squat', 'side')).toThrow(/not computed/)
  })

  it('turns P(incorrect) into a quality of 0-100', async () => {
    const names: string[] = spec.inputs.names
    const row = examples.inputs[0]
    const summary = Object.fromEntries(names.map((n, i) => [n, row[i] ?? Number.NaN]))
    const rep: RepFeatures = { summary, nFrames: row[names.indexOf('n_frames')]!, durationS: row[names.indexOf('duration_s')]! }
    const family = names.find((n, i) => n.startsWith('family_') && row[i] === 1)!.replace('family_', '')
    const code = family === 'shoulder_flexion' ? 'forward_arm_raise' : family
    const cam = names.find((n, i) => n.startsWith('cam_') && row[i] === 1)!.replace('cam_', '') as 'front' | 'side'
    if (family === 'other') return
    const q = await model.quality(rep, code, cam)
    expect(q).toBeCloseTo(100 * (1 - examples.outputs.p_incorrect_calibrated[0]), 1)
  })
})

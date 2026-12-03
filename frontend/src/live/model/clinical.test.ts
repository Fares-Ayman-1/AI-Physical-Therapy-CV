// Model D: the app's set numbers equal Python's (models/clinical/sets.py) on real KIMORE training sets, and the
// ONNX file in the browser runtime gives Python's scores (fixture made by `python -m models.export.clinical --fixture`).
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

import * as ort from 'onnxruntime-web/wasm'
import { beforeAll, describe, expect, it } from 'vitest'

import { ClinicalModel, groups, setInput, type Rep, type Spec } from './clinical'
import { BUNDLE } from './quality'

const PUBLIC = join(import.meta.dirname, '../../../public/models', BUNDLE, 'clinical')
const spec = JSON.parse(readFileSync(join(PUBLIC, 'model.json'), 'utf8')) as Spec
const fixture = JSON.parse(readFileSync(join(import.meta.dirname, '__fixtures__/clinical_sets.json'), 'utf8')) as {
  names: string[]
  sets: { set_id: string; exercise: string; reps: Rep[]; x: (number | null)[]; ts: number }[]
}

let model: ClinicalModel

beforeAll(async () => {
  ort.env.wasm.numThreads = 1
  ort.env.wasm.wasmPaths = `${pathToFileURL(join(import.meta.dirname, '../../../node_modules/onnxruntime-web/dist')).href}/`
  const session = await ort.InferenceSession.create(readFileSync(join(PUBLIC, 'model.onnx')), { executionProviders: ['wasm'] })
  model = new ClinicalModel(spec, session as never, (data, dims) => new ort.Tensor('float64', data, dims))
})

describe('model D in the app', () => {
  it('reads the inputs in the model order', () => {
    expect(spec.inputs.names).toEqual(fixture.names)
  })

  it('makes the same set numbers as Python and gives the same score', async () => {
    for (const s of fixture.sets) {
      const x = setInput(spec, s.reps, s.exercise)
      s.x.forEach((want, k) => {
        if (want === null) return expect(x[k], `${s.set_id} ${spec.inputs.names[k]}`).toBeNaN()
        expect(Math.abs(x[k] - want), `${s.set_id} ${spec.inputs.names[k]}`).toBeLessThanOrEqual(1e-9 * Math.max(1, Math.abs(want)))
      })
      const [ts] = await model.scores([x])
      expect(Math.abs(ts - s.ts)).toBeLessThan(1e-4)
    }
  })

  it('scores only the mapped exercises, in groups of 5', async () => {
    expect(model.knows('squat') && model.knows('shoulder_abduction') && model.knows('forward_arm_raise')).toBe(true)
    expect(model.knows('elbow_flexion') || model.knows('knee_extension') || model.knows('sit_to_stand')).toBe(false)
    expect(groups([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]).map((g) => g.length)).toEqual([5, 5])
    expect(groups([1, 2, 3, 4, 5, 6, 7, 8]).map((g) => g.length)).toEqual([5, 3])
    const reps = fixture.sets.find((s) => s.exercise === 'squatting')!.reps
    const score = await model.sessionScore('squat', reps)
    expect(score).not.toBeNull()
    expect(score!).toBeGreaterThanOrEqual(10)
    expect(score!).toBeLessThanOrEqual(50)
    expect(await model.sessionScore('elbow_flexion', reps)).toBeNull()
    expect(await model.sessionScore('squat', reps.slice(0, 2))).toBeNull()
  })
})

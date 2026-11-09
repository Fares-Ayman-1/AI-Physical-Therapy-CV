// Port of prototype/pt_demo/exercise.py. The live session gets each exercise from the API
// (GET /exercises/{id}): `rules` holds the counting thresholds and each mistake's detection settings,
// `mistakes` the weight and the message in the patient's language. The plan's target angle wins over the
// exercise's default.

export type MistakeType = 'rom' | 'too_fast' | 'metric_max'

export type ErrorRule = {
  id: string
  type: MistakeType
  weight: number
  message: string
  metric?: string
  threshold?: number
  minSeconds?: number
}

export type Exercise = {
  code: string
  anglePoints: readonly [string, string, string]
  angleLabel: string
  direction: 'increase' | 'decrease'
  restAngle: number
  enterAngle: number
  exitAngle: number
  targetAngle: number | null
  romTolerance: number
  minRepSeconds: number
  required: string[]
  errors: ErrorRule[]
}

/** The parts of the API's exercise detail the engine reads. */
export type ExerciseDetail = {
  code: string
  rules: Record<string, unknown>
  mistakes: { code: string; weight: number; message: string }[]
}

type DetectSettings = { id: string; type: MistakeType; metric?: string; threshold?: number; min_seconds?: number }

export function buildExercise(detail: ExerciseDetail, planTarget: number | null = null): Exercise {
  const r = detail.rules as {
    angle?: { points: [string, string, string]; label: string }
    direction?: 'increase' | 'decrease'
    rest_angle?: number
    enter_angle?: number
    exit_angle?: number
    target_angle?: number | null
    rom_tolerance?: number
    min_rep_seconds?: number
    required?: string[]
    errors?: DetectSettings[]
  }
  if (!r.angle || !r.direction || r.enter_angle === undefined || r.exit_angle === undefined || r.rest_angle === undefined) {
    throw new Error(`${detail.code}: the exercise has no live rules yet`)
  }
  const weights = new Map(detail.mistakes.map((m) => [m.code, m]))
  const errors: ErrorRule[] = (r.errors ?? []).map((d) => ({
    id: d.id,
    type: d.type,
    weight: Number(weights.get(d.id)?.weight ?? 1),
    message: weights.get(d.id)?.message ?? '',
    metric: d.metric,
    threshold: d.threshold,
    minSeconds: d.min_seconds,
  }))
  const ex: Exercise = {
    code: detail.code,
    anglePoints: r.angle.points,
    angleLabel: r.angle.label,
    direction: r.direction,
    restAngle: r.rest_angle,
    enterAngle: r.enter_angle,
    exitAngle: r.exit_angle,
    targetAngle: planTarget ?? r.target_angle ?? null,
    romTolerance: r.rom_tolerance ?? 10,
    minRepSeconds: r.min_rep_seconds ?? 0.8,
    required: r.required ?? [...r.angle.points],
    errors,
  }
  if (sign(ex) * ex.enterAngle <= sign(ex) * ex.exitAngle) {
    throw new Error(`${detail.code}: enter_angle must be further into the movement than exit_angle`)
  }
  return ex
}

export const sign = (ex: Pick<Exercise, 'direction'>) => (ex.direction === 'increase' ? 1 : -1)

/** Degrees from rest to target (or to the enter line when the exercise has no target). */
export function targetRom(ex: Exercise): number {
  return Math.abs((ex.targetAngle ?? ex.enterAngle) - ex.restAngle)
}

/** 0 at rest, 1 at the target angle. */
export function progress(ex: Exercise, angle: number): number {
  return (sign(ex) * (angle - ex.restAngle)) / targetRom(ex)
}

export const totalWeight = (ex: Exercise) => ex.errors.reduce((sum, e) => sum + e.weight, 0)

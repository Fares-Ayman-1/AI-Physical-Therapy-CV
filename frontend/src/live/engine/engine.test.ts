// Port of prototype/tests/test_logic.py: simulated people doing reps (good and bad) go through the real
// tracker, with no camera. The exercise files are the prototype's own (prototype/exercises/*.json), turned
// into the shape the API sends, so the browser engine is checked against the same knowledge base.
import { describe, expect, it } from 'vitest'

import elbow from '../../../../prototype/exercises/elbow_flexion.json'
import abduction from '../../../../prototype/exercises/shoulder_abduction.json'
import squat from '../../../../prototype/exercises/squat.json'
import { RepCounter } from './counter'
import type { ExerciseDetail } from './exercise'
import { buildExercise } from './exercise'
import { Feedback } from './feedback'
import type { Point } from './geometry'
import { jointAngle, NAMES, tiltFromVertical } from './geometry'
import { ExerciseTracker } from './tracker'

const FPS = 30
const MESSAGES = { good: 'Good rep!', great: 'Great, keep going!', notVisible: 'Make sure your whole body is visible.' }

// Seeded random numbers, so every run sees the same noise.
function random(seed: number) {
  let a = seed
  const next = () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
  return (sd: number) => sd * Math.sqrt(-2 * Math.log(next() || 1e-9)) * Math.cos(2 * Math.PI * next())
}
const noise = random(0)

type Segment = { seconds: number; pose: (u: number) => Point[] }

type PrototypeFile = {
  id: string
  angle: { points: [string, string, string]; label: string }
  errors: { id: string; type: string; weight: number; metric?: string; threshold?: number; min_seconds?: number; message: { en: string } }[]
  [key: string]: unknown
}

/** A prototype exercise file in the shape GET /exercises/{id} returns. */
function fromPrototype(file: PrototypeFile): ExerciseDetail {
  const { errors, ...rules } = file
  return {
    code: file.id,
    rules: { ...rules, errors: errors.map(({ id, type, metric, threshold, min_seconds }) => ({ id, type, metric, threshold, min_seconds })) },
    mistakes: errors.map((e) => ({ code: e.id, weight: e.weight, message: e.message.en })),
  }
}

/** 0 -> 1 -> 0 smoothly for u in [0, 1]. */
const bump = (u: number) => 0.5 - 0.5 * Math.cos(2 * Math.PI * u)

const emptyPose = (): Point[] => Array.from({ length: 33 }, () => [0, 0] as const)
const add = (p: Point, dx: number, dy: number): Point => [p[0] + dx, p[1] + dy]
const jitter = (xy: Point[], sd: number) => xy.map((p) => add(p, noise(sd), noise(sd)))
function put(xy: Point[], name: string, p: Point) {
  for (const side of ['left', 'right']) xy[NAMES[`${side}_${name}`]] = p
}

/** Feeds `seconds` of frames; angleFns get u in [0, 1]. Returns the finished reps. */
function play(tracker: ExerciseTracker, segments: Segment[], vis: number[]) {
  let t = 0
  const reps = []
  for (const { seconds, pose } of segments) {
    const n = Math.floor(seconds * FPS)
    for (let i = 0; i < n; i++) {
      const res = tracker.process(pose(i / Math.max(n - 1, 1)), vis, t)
      if (res.rep) reps.push(res.rep)
      t += 1 / FPS
    }
  }
  return reps
}

// ---- simulated squat (side view) ----------------------------------------------------------------------------------
function squatPose(kneeDeg: number, leanDeg: number): Point[] {
  const xy = emptyPose()
  const ankle: Point = [320, 420]
  const knee = add(ankle, 0, -110)
  const th = (kneeDeg * Math.PI) / 180
  const hip = add(knee, -110 * Math.sin(th), 110 * Math.cos(th)) // the hip moves back as the knee bends
  const ph = (leanDeg * Math.PI) / 180
  const shoulder = add(hip, 130 * Math.sin(ph), -130 * Math.cos(ph)) // the trunk leans forward
  const parts: [string, Point][] = [
    ['ankle', ankle], ['knee', knee], ['hip', hip], ['shoulder', shoulder], ['ear', add(shoulder, 5, -45)],
    ['elbow', add(shoulder, 20, 60)], ['wrist', add(shoulder, 45, 100)], ['heel', add(ankle, -10, 10)], ['foot', add(ankle, 25, 12)],
  ]
  for (const [name, p] of parts) put(xy, name, p)
  xy[0] = add(shoulder, 20, -40)
  return jitter(xy, 1.0)
}

function sideViewVisibility() {
  const vis = Array<number>(33).fill(0.3) // the far (right) side is hidden
  for (const i of [0, 7, 11, 13, 15, 23, 25, 27, 29, 31]) vis[i] = 0.95
  return vis
}

describe('live engine (ported from the prototype)', () => {
  it('measures angles', () => {
    expect(jointAngle([400, 400], [550, 600], [450, 800])).toBeCloseTo(116.57, 1) // example from the guide
    expect(tiltFromVertical([0, 100], [0, 0])).toBeCloseTo(0, 6) // straight up
    expect(tiltFromVertical([0, 100], [100, 0])).toBeCloseTo(45, 6)
  })

  it('loads every prototype exercise file', () => {
    for (const file of [squat, abduction, elbow]) expect(() => buildExercise(fromPrototype(file as unknown as PrototypeFile))).not.toThrow()
  })

  it('ignores jitter near one line', () => {
    const counter = new RepCounter('decrease', 140, 160, 0.8)
    for (let i = 0; i < 300; i++) counter.update(160 + noise(4), i / FPS) // standing still, shaking around 160°
    expect(counter.count).toBe(0)
  })

  it('keeps pose errors out of the peak angle', () => {
    // An elbow curl from 160° down to 50° and back; frames 20-21 jump to 7° and frame 25 to 30° (pose errors).
    const counter = new RepCounter('decrease', 120, 145, 0.8)
    let rep = null
    for (let i = 0; i <= 60; i++) {
      let angle = 160 - 110 * bump(i / 60)
      if (i === 20 || i === 21) angle = 7
      if (i === 25) angle = 30
      const event = counter.update(angle, i / FPS)
      if (event?.kind === 'completed') rep = event.rep
    }
    expect(counter.count).toBe(1)
    expect(rep!.peakAngle).toBeGreaterThan(49) // the real bottom (50°), not the 7° or the one-frame 30°
    expect(rep!.peakAngle).toBeLessThan(52)
  })

  it('judges a squat session', () => {
    const tracker = new ExerciseTracker(buildExercise(fromPrototype(squat as unknown as PrototypeFile)), MESSAGES)
    const plan: [number, number, number][] = [
      [95, 2.4, 30], // good
      [122, 2.4, 25], // not deep enough
      [95, 1.4, 30], // too fast
      [95, 2.4, 62], // leans forward too much
      [95, 2.4, 30], // good
    ]
    const segments: Segment[] = [{ seconds: 1, pose: () => squatPose(170, 15) }]
    for (const [bottom, seconds, lean] of plan) {
      segments.push({ seconds, pose: (u) => squatPose(170 - (170 - bottom) * bump(u), 15 + (lean - 15) * bump(u)) })
      segments.push({ seconds: 0.7, pose: () => squatPose(170, 15) })
    }
    const reps = play(tracker, segments, sideViewVisibility())
    expect(reps.map((r) => [...r.errors].sort())).toEqual([[], ['incomplete_rom'], ['too_fast'], ['trunk_lean'], []])
    expect(tracker.sides.side).toBe('left')
    expect(tracker.session.reps).toHaveLength(5)
    expect(tracker.session.correctCount).toBe(2)
    expect(reps[1].score).toBeLessThan(100)
    expect(reps[0].score).toBe(100)
  })

  it('judges a shoulder abduction session (front view)', () => {
    const pose = (armDeg: number, shrugPx: number): Point[] => {
      const xy = emptyPose()
      for (const [side, x, d] of [['left', 360, 1], ['right', 280, -1]] as const) {
        const sh: Point = [x, 200 - (side === 'left' ? shrugPx : 0)]
        const a = ((side === 'left' ? armDeg : 20) * Math.PI) / 180
        const elbowP = add(sh, 90 * d * Math.sin(a), 90 * Math.cos(a))
        xy[NAMES[`${side}_shoulder`]] = sh
        xy[NAMES[`${side}_elbow`]] = elbowP
        xy[NAMES[`${side}_wrist`]] = add(elbowP, 80 * d * Math.sin(a), 80 * Math.cos(a))
        xy[NAMES[`${side}_hip`]] = [x - 10 * d, 380]
        xy[NAMES[`${side}_ear`]] = [x - 15 * d, 150]
        xy[NAMES[`${side}_knee`]] = [x - 10 * d, 500]
        xy[NAMES[`${side}_ankle`]] = [x - 10 * d, 610]
      }
      xy[0] = [320, 140]
      return jitter(xy, 0.8)
    }
    const tracker = new ExerciseTracker(buildExercise(fromPrototype(abduction as unknown as PrototypeFile)), MESSAGES, 'left')
    const segments: Segment[] = [{ seconds: 1, pose: () => pose(20, 0) }]
    for (const [top, shrug] of [[150, 0], [120, 0], [150, 25]]) { // good, too low, shrugging
      segments.push({ seconds: 2.6, pose: (u) => pose(20 + (top - 20) * bump(u), shrug * bump(u)) })
      segments.push({ seconds: 0.7, pose: () => pose(20, 0) })
    }
    const reps = play(tracker, segments, Array<number>(33).fill(0.95))
    expect(reps.map((r) => [...r.errors].sort())).toEqual([[], ['incomplete_rom'], ['shoulder_shrug']])
  })

  it('shows one message at a time, most important first, with a cool-down', () => {
    const fb = new Feedback()
    fb.offer([[0, 'good', 'Good rep!']], 0)
    fb.offer([[8, 'error', 'Keep your chest up.']], 1) // more important: replaces at once
    expect(fb.current(1)?.text).toBe('Keep your chest up.')
    fb.offer([[0, 'good', 'Great, keep going!']], 2) // less important: waits for the cool-down
    expect(fb.current(2)?.text).toBe('Keep your chest up.')
    fb.offer([], 3.6) // cool-down over: the waiting message appears
    expect(fb.current(3.6)?.text).toBe('Great, keep going!')
    fb.offer([[0, 'good', 'Great, keep going!']], 7) // the same sentence within 6 s is not repeated
    expect(fb.current(7)).toBeNull()
  })

  // Not in the prototype: the knee rule as seeded (inner hip-knee-ankle angle, 90° hanging, target 170°).
  it('counts and judges a seated knee extension', () => {
    const knee: ExerciseDetail = {
      code: 'knee_extension',
      rules: {
        angle: { points: ['hip', 'knee', 'ankle'], label: 'Knee' }, direction: 'increase', rest_angle: 90, enter_angle: 115,
        exit_angle: 100, target_angle: 170, rom_tolerance: 10, min_rep_seconds: 0.8, required: ['hip', 'knee', 'ankle'],
        errors: [{ id: 'incomplete_rom', type: 'rom' }, { id: 'too_fast', type: 'too_fast', min_seconds: 1.5 }],
      },
      mistakes: [{ code: 'incomplete_rom', weight: 10, message: 'Straighten your knee fully.' }, { code: 'too_fast', weight: 4, message: 'Move more slowly.' }],
    }
    const seated = (inner: number): Point[] => {
      const xy = emptyPose()
      const hip: Point = [300, 300]
      const kneeP: Point = [400, 300] // the thigh lies level on the chair
      const th = ((inner - 90) * Math.PI) / 180 // 0 = lower leg hanging straight down
      put(xy, 'hip', hip)
      put(xy, 'knee', kneeP)
      put(xy, 'ankle', add(kneeP, 100 * Math.sin(th), 100 * Math.cos(th)))
      put(xy, 'shoulder', add(hip, -10, -150))
      return jitter(xy, 0.8)
    }
    const tracker = new ExerciseTracker(buildExercise(knee, 170), MESSAGES)
    const segments: Segment[] = [{ seconds: 1, pose: () => seated(90) }]
    for (const [top, seconds] of [[172, 2.6], [150, 2.6], [168, 2.6], [172, 1.2]]) { // good, short, good, too fast (a rep under 0.8 s is not counted at all)
      segments.push({ seconds, pose: (u) => seated(90 + (top - 90) * bump(u)) })
      segments.push({ seconds: 0.7, pose: () => seated(90) })
    }
    const reps = play(tracker, segments, sideViewVisibility())
    expect(reps.map((r) => r.errors)).toEqual([[], ['incomplete_rom'], [], ['too_fast']])
    expect(reps[0].peakAngle).toBeGreaterThan(165)
    expect(tracker.session.score()).toBeGreaterThan(50)
  })
})

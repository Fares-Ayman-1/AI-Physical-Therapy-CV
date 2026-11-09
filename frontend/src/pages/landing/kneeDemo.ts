// The landing page's demo session: a seated knee extension, 10 repetitions, played in a loop. The numbers
// follow the real knee-extension rules (backend/app/seed/library.py): the inner knee angle goes from 90°
// (lower leg hanging) toward 170° (target, tolerance 10°), so a repetition that peaks below 160° gets
// "Straighten your knee fully".

export const REST_ANGLE = 90
export const TARGET = 170
export const TOLERANCE = 10
export const REPS = 10

/** How far each of the 10 repetitions goes. Two fall short, as in a real session. */
const PEAKS = [172, 168, 171, 156, 170, 173, 169, 154, 171, 172]

const REST = 0.7
const UP = 1.3
const HOLD = 0.5
const DOWN = 1.3
const REP_SECONDS = REST + UP + HOLD + DOWN
const PAUSE = 2 // after the 10th repetition, before the loop starts again
export const LOOP_SECONDS = REPS * REP_SECONDS + PAUSE

export type Phase = 'rest' | 'up' | 'hold' | 'down' | 'pause'
export type Feedback = 'good' | 'fix' | null

export type DemoFrame = {
  /** Inner knee angle shown to the user, in degrees (90 = lower leg hanging, 180 = straight). */
  angle: number
  /** Repetitions finished so far, 0-10. */
  done: number
  phase: Phase
  /** The message on screen: from the hold of a repetition until the next one starts rising. */
  feedback: Feedback
}

const ease = (x: number) => (x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2) // ease in and out

const verdict = (rep: number): Feedback => (PEAKS[rep] >= TARGET - TOLERANCE ? 'good' : 'fix')

const between = (peak: number, x: number) => REST_ANGLE + (peak - REST_ANGLE) * x

/** The demo at `seconds` since it started (any value; it loops). */
export function demoAt(seconds: number): DemoFrame {
  const t = ((seconds % LOOP_SECONDS) + LOOP_SECONDS) % LOOP_SECONDS
  const rep = Math.floor(t / REP_SECONDS)
  if (rep >= REPS) return { angle: REST_ANGLE, done: REPS, phase: 'pause', feedback: verdict(REPS - 1) }

  const peak = PEAKS[rep]
  const s = t - rep * REP_SECONDS
  const previous = rep > 0 ? verdict(rep - 1) : null
  if (s < REST) return { angle: REST_ANGLE, done: rep, phase: 'rest', feedback: previous }
  if (s < REST + UP) return { angle: between(peak, ease((s - REST) / UP)), done: rep, phase: 'up', feedback: previous }
  if (s < REST + UP + HOLD) return { angle: peak, done: rep, phase: 'hold', feedback: verdict(rep) }
  const down = (s - REST - UP - HOLD) / DOWN
  return { angle: between(peak, 1 - ease(down)), done: rep, phase: 'down', feedback: verdict(rep) }
}

/** Where the 3D loop starts: the hold of the 8th repetition, one that falls short. */
export const START_SECONDS = 7 * REP_SECONDS + REST + UP + HOLD / 2

/** The still picture (reduced motion, no WebGL, and while the 3D scene loads) is that same moment, so the
 *  3D scene takes over without a jump. */
export const STILL: DemoFrame = demoAt(START_SECONDS)

/** The knee angle as a turn of the shin from hanging straight down: 90° hangs, 180° is level (straight knee). */
export const shinTurn = (angle: number) => ((angle - REST_ANGLE) * Math.PI) / 180

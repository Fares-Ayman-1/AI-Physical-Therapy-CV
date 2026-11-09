// The landing page's demo session: a seated knee extension, 10 repetitions, played in a loop. The numbers
// follow the real knee-extension rules (backend/app/seed/library.py): rest 0°, target 110°, tolerance 10°,
// so a repetition that peaks below 100° gets "Straighten your knee fully".

export const TARGET = 110
export const TOLERANCE = 10
export const REPS = 10

/** How high each of the 10 repetitions goes. Two fall short, as in a real session. */
const PEAKS = [112, 108, 111, 96, 110, 113, 109, 94, 111, 112]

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
  /** Knee angle shown to the user, in degrees (0 = leg hanging). */
  angle: number
  /** Repetitions finished so far, 0-10. */
  done: number
  phase: Phase
  /** The message on screen: from the hold of a repetition until the next one starts rising. */
  feedback: Feedback
}

const ease = (x: number) => (x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2) // ease in and out

const verdict = (rep: number): Feedback => (PEAKS[rep] >= TARGET - TOLERANCE ? 'good' : 'fix')

/** The demo at `seconds` since it started (any value; it loops). */
export function demoAt(seconds: number): DemoFrame {
  const t = ((seconds % LOOP_SECONDS) + LOOP_SECONDS) % LOOP_SECONDS
  const rep = Math.floor(t / REP_SECONDS)
  if (rep >= REPS) return { angle: 0, done: REPS, phase: 'pause', feedback: verdict(REPS - 1) }

  const peak = PEAKS[rep]
  const s = t - rep * REP_SECONDS
  const previous = rep > 0 ? verdict(rep - 1) : null
  if (s < REST) return { angle: 0, done: rep, phase: 'rest', feedback: previous }
  if (s < REST + UP) return { angle: peak * ease((s - REST) / UP), done: rep, phase: 'up', feedback: previous }
  if (s < REST + UP + HOLD) return { angle: peak, done: rep, phase: 'hold', feedback: verdict(rep) }
  const down = (s - REST - UP - HOLD) / DOWN
  return { angle: peak * (1 - ease(down)), done: rep, phase: 'down', feedback: verdict(rep) }
}

/** Where the 3D loop starts: the hold of the 8th repetition, one that falls short. */
export const START_SECONDS = 7 * REP_SECONDS + REST + UP + HOLD / 2

/** The still picture (reduced motion, no WebGL, and while the 3D scene loads) is that same moment, so the
 *  3D scene takes over without a jump. */
export const STILL: DemoFrame = demoAt(START_SECONDS)

/** The knee angle as a turn of the shin on screen: 0° hangs straight down, the target is a little above level. */
export const shinTurn = (angle: number) => (angle * 0.85 * Math.PI) / 180

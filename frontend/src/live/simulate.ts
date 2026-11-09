// Development only (?simulate on the session page): a made-up person doing the exercise, fed to the real
// engine instead of camera frames. For checking the live screens without a camera, and for demos on a
// computer without one. Never part of the production build (imported behind import.meta.env.DEV).
import type { Exercise } from './engine/exercise'
import type { Point } from './engine/geometry'
import { NAMES } from './engine/geometry'
import type { PoseFrame } from './pose'

export const SIM_WIDTH = 640
export const SIM_HEIGHT = 480

const REP_S = 2.6
const REST_S = 0.8
/** How far each repetition goes, as a share of the way to the target: every fourth falls short. */
const REACH = [1.03, 1.0, 1.02, 0.6, 1.04, 0.99, 1.01, 0.62]

const bump = (u: number) => 0.5 - 0.5 * Math.cos(2 * Math.PI * u)

/** The pose at `seconds` since the session started. The measured angle follows reps of the exercise. */
export function simulatedPose(ex: Exercise, seconds: number): PoseFrame {
  const cycle = REP_S + REST_S
  const k = Math.floor(seconds / cycle)
  const u = (seconds - k * cycle) / REP_S
  const target = ex.targetAngle ?? ex.enterAngle + (ex.enterAngle - ex.restAngle)
  const peak = ex.restAngle + (target - ex.restAngle) * REACH[k % REACH.length]
  const angle = u <= 1 ? ex.restAngle + (peak - ex.restAngle) * bump(u) : ex.restAngle

  // Put the middle joint in the centre, the first arm pointing left, the second turned by `angle`.
  const [aName, bName, cName] = ex.anglePoints
  const b: Point = [SIM_WIDTH / 2, SIM_HEIGHT / 2]
  const a: Point = [b[0] - 110, b[1]]
  const turn = Math.PI - (angle * Math.PI) / 180
  const c: Point = [b[0] + 110 * Math.cos(turn), b[1] + 110 * Math.sin(turn)]

  const xy: Point[] = Array.from({ length: 33 }, () => [b[0], b[1] - 150] as const)
  const vis = Array<number>(33).fill(0.2)
  const place = (joint: string, p: Point) => {
    for (const side of ['left', 'right']) {
      const i = NAMES[`${side}_${joint}`] ?? NAMES[joint]
      if (i === undefined) continue
      xy[i] = p
      vis[i] = 0.95 // both sides, so a plan for either side can be simulated
    }
  }
  // the other required joints stand still, upright above the hip, so posture checks stay quiet
  place('hip', [b[0] - 80, b[1] + 40])
  place('shoulder', [b[0] - 80, b[1] - 120])
  place('ear', [b[0] - 78, b[1] - 170])
  place('elbow', [b[0] - 60, b[1] - 40])
  place('wrist', [b[0] - 40, b[1] + 20])
  place('knee', [b[0] + 20, b[1] + 60])
  place('ankle', [b[0] + 30, b[1] + 160])
  place(aName, a)
  place(bName, b)
  place(cName, c)
  return { xy, vis }
}

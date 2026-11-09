// Port of prototype/pt_demo/landmarks.py and geometry.py: MediaPipe Pose landmark numbers, the drawn
// skeleton, and angles in image (pixel) coordinates.

export type Point = readonly [number, number]
/** The 33 MediaPipe Pose landmarks of one frame, in pixels. */
export type Pose = readonly Point[]
export type Side = 'left' | 'right'

export const NAMES: Record<string, number> = {
  nose: 0,
  left_ear: 7, right_ear: 8,
  left_shoulder: 11, right_shoulder: 12,
  left_elbow: 13, right_elbow: 14,
  left_wrist: 15, right_wrist: 16,
  left_hip: 23, right_hip: 24,
  left_knee: 25, right_knee: 26,
  left_ankle: 27, right_ankle: 28,
  left_heel: 29, right_heel: 30,
  left_foot: 31, right_foot: 32,
}

/** Bones drawn on screen (face and fingers are left out on purpose). */
export const SKELETON: readonly (readonly [number, number])[] = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16],
  [11, 23], [12, 24], [23, 24],
  [23, 25], [25, 27], [27, 29], [29, 31], [27, 31],
  [24, 26], [26, 28], [28, 30], [30, 32], [28, 32],
]

/** 'knee' + 'left' gives 25. Joints without a side (e.g. 'nose') are looked up directly. */
export function idx(joint: string, side: Side): number {
  const n = NAMES[joint] ?? NAMES[`${side}_${joint}`]
  if (n === undefined) throw new Error(`unknown joint '${joint}'`)
  return n
}

const deg = (rad: number) => (rad * 180) / Math.PI
const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x))

/** Angle at point b (degrees) between the arrows b->a and b->c. NaN when two points coincide. */
export function jointAngle(a: Point, b: Point, c: Point): number {
  const ba = [a[0] - b[0], a[1] - b[1]]
  const bc = [c[0] - b[0], c[1] - b[1]]
  const denom = Math.hypot(ba[0], ba[1]) * Math.hypot(bc[0], bc[1])
  if (denom < 1e-6) return Number.NaN
  return deg(Math.acos(clamp((ba[0] * bc[0] + ba[1] * bc[1]) / denom, -1, 1)))
}

/** Angle (degrees) between the line bottom->top and straight up in the image. 0 = perfectly upright. */
export function tiltFromVertical(bottom: Point, top: Point): number {
  const v = [top[0] - bottom[0], top[1] - bottom[1]]
  const norm = Math.hypot(v[0], v[1])
  if (norm < 1e-6) return Number.NaN
  return deg(Math.acos(clamp(-v[1] / norm, -1, 1))) // image y grows downward, so "up" is (0, -1)
}

/** How far the trunk (hip -> shoulder on the visible side) leans away from vertical, in degrees. */
export function trunkTilt(xy: Pose, side: Side): number {
  return tiltFromVertical(xy[idx('hip', side)], xy[idx('shoulder', side)])
}

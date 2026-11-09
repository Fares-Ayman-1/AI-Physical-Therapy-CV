// Port of prototype/pt_demo/rules.py. Mistake detection: live checks while a rep is in progress, and
// end-of-rep checks, then the per-rep penalty score.
import type { RepStats } from './counter'
import { duration } from './counter'
import type { ErrorRule, Exercise } from './exercise'
import { sign, totalWeight } from './exercise'
import type { Pose, Side } from './geometry'
import { idx, jointAngle, trunkTilt } from './geometry'

/** Each metric returns a number, or null when it cannot be measured in this frame. */
type Metric = (xy: Pose, side: Side, base: Pose) => number | null

const METRICS: Record<string, Metric> = {
  trunk_tilt: (xy, side) => trunkTilt(xy, side),
  trunk_tilt_change: (xy, side, base) => Math.abs(trunkTilt(xy, side) - trunkTilt(base, side)),
  /** How much the shoulder moved up toward the ear since the rep started (0.3 = 30% closer). */
  shoulder_elevation: (xy, side, base) => {
    const ear = idx('ear', side)
    const sh = idx('shoulder', side)
    const gapNow = xy[sh][1] - xy[ear][1]
    const gapBase = base[sh][1] - base[ear][1]
    if (gapBase < 5) return null // ear not clearly above the shoulder: cannot judge
    return (gapBase - gapNow) / gapBase
  },
  /** How much the upper arm moved away from its starting position (degrees). */
  upper_arm_drift: (xy, side, base) => {
    const [h, s, e] = ['hip', 'shoulder', 'elbow'].map((j) => idx(j, side))
    return Math.abs(jointAngle(xy[h], xy[s], xy[e]) - jointAngle(base[h], base[s], base[e]))
  },
}

/** Collects measurements during one rep and decides which mistakes happened. */
export class RepJudge {
  private readonly liveRules: ErrorRule[]
  private baseline: Pose | null = null
  private side: Side = 'left'
  flagged = new Set<string>()
  private readonly ex: Exercise

  constructor(ex: Exercise) {
    this.ex = ex
    this.liveRules = ex.errors.filter((e) => e.type === 'metric_max')
    for (const rule of this.liveRules) {
      if (!rule.metric || !(rule.metric in METRICS)) throw new Error(`unknown metric '${rule.metric}' in ${ex.code}`)
    }
  }

  start(xy: Pose | null, side: Side) {
    this.baseline = xy ? xy.map((p) => [p[0], p[1]] as const) : null
    this.side = side
    this.flagged = new Set()
  }

  /** Call every frame during a rep. Returns mistakes that just appeared (for instant feedback). */
  update(xy: Pose): ErrorRule[] {
    const fired: ErrorRule[] = []
    if (!this.baseline) return fired
    for (const rule of this.liveRules) {
      const value = METRICS[rule.metric!](xy, this.side, this.baseline)
      if (value === null || Number.isNaN(value)) continue
      if (value > (rule.threshold ?? Infinity) && !this.flagged.has(rule.id)) {
        this.flagged.add(rule.id)
        fired.push(rule)
      }
    }
    return fired
  }

  /** Call when a rep ends. Returns all mistakes of the rep, most important first. */
  finish(rep: RepStats): ErrorRule[] {
    const errors = this.ex.errors.filter((r) => this.flagged.has(r.id))
    const s = sign(this.ex)
    for (const rule of this.ex.errors) {
      if (rule.type === 'rom' && this.ex.targetAngle !== null && s * rep.peakAngle < s * this.ex.targetAngle - this.ex.romTolerance) {
        errors.push(rule)
      } else if (rule.type === 'too_fast' && duration(rep) < (rule.minSeconds ?? 0)) {
        errors.push(rule)
      }
    }
    return errors.sort((a, b) => b.weight - a.weight)
  }
}

/** Penalty score: 100 minus the share of the exercise's mistake weight this rep lost. */
export function repScore(ex: Exercise, errors: ErrorRule[]): number {
  const total = totalWeight(ex)
  if (total === 0) return 100
  const lost = errors.reduce((sum, e) => sum + e.weight, 0)
  return Math.round(1000 * (1 - lost / total)) / 10
}

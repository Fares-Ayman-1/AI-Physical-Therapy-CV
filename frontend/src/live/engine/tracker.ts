// Port of prototype/pt_demo/tracker.py. Everything between the pose model and the screen:
// pose landmarks -> smoothing -> side choice -> joint angle -> rep counter -> mistake rules -> results.
// No camera or drawing code, so it is tested with simulated poses (engine.test.ts).
import type { CounterState } from './counter'
import { RepCounter } from './counter'
import type { Exercise } from './exercise'
import type { Candidate } from './feedback'
import { OneEuroFilter } from './filters'
import type { Point, Pose, Side } from './geometry'
import { idx, jointAngle } from './geometry'
import type { RepFeatures } from '../model/recorder'
import { RepRecorder } from '../model/recorder'
import { RepJudge } from './rules'
import type { RepResult } from './session'
import { Session } from './session'

export const VISIBLE = 0.5 // landmarks below this visibility are not trusted
export const MISSING_GRACE_S = 1.0 // how long key joints may be hidden before the patient is warned

export type Messages = { good: string; great: string; notVisible: string }

export type FrameResult = {
  xy: Pose | null
  visible: boolean
  side: Side
  angle: number | null
  state: CounterState
  count: number
  liveErrors: Set<string>
  /** Candidates for the feedback manager. */
  messages: Candidate[]
  rep: RepResult | null
  /** The finished rep's numbers for the AI models (null when the frames could not be cleaned). */
  features: RepFeatures | null
}

/** Picks the body side the camera sees best, and avoids flipping back and forth. */
export class SidePicker {
  side: Side
  private score = { left: 0, right: 0 }
  private readonly joints: string[]
  private readonly fixed: Side | 'auto'

  constructor(joints: string[], fixed: Side | 'auto' = 'auto') {
    this.joints = joints
    this.fixed = fixed
    this.side = fixed === 'auto' ? 'left' : fixed
  }

  update(vis: readonly number[]): Side {
    if (this.fixed !== 'auto') return this.fixed
    for (const s of ['left', 'right'] as const) {
      const v = this.joints.reduce((sum, j) => sum + vis[idx(j, s)], 0) / this.joints.length
      this.score[s] = 0.9 * this.score[s] + 0.1 * v
    }
    const other: Side = this.side === 'left' ? 'right' : 'left'
    if (this.score[other] > this.score[this.side] + 0.15) this.side = other
    return this.side
  }
}

export class ExerciseTracker {
  readonly session: Session
  readonly sides: SidePicker
  readonly counter: RepCounter
  /** The raw frames of the current set, for the AI models' features (live/model/recorder.ts). */
  readonly recorder = new RepRecorder()
  private readonly judge: RepJudge
  private readonly filter: OneEuroFilter | null
  readonly ex: Exercise
  private readonly messages: Messages
  private missingSince: number | null = null
  private correctStreak = 0

  constructor(ex: Exercise, messages: Messages, side: Side | 'auto' = 'auto', smooth = true) {
    this.ex = ex
    this.messages = messages
    this.filter = smooth ? new OneEuroFilter() : null
    this.sides = new SidePicker([...ex.anglePoints], side)
    this.counter = new RepCounter(ex.direction, ex.enterAngle, ex.exitAngle, ex.minRepSeconds)
    this.judge = new RepJudge(ex)
    this.session = new Session(ex)
  }

  /** Between sets: the next reps count from 1 in set `setNo`, the results so far are kept. */
  nextSet(setNo: number) {
    this.counter.reset()
    this.recorder.reset()
    this.session.setNo = setNo
    this.correctStreak = 0
  }

  /** Which of the required joints are seen well enough now (for the camera check). */
  visibleJoints(vis: readonly number[]): Record<string, boolean> {
    const side = this.sides.update(vis)
    return Object.fromEntries(this.ex.required.map((j) => [j, vis[idx(j, side)] >= VISIBLE]))
  }

  /** Process one frame. `xy` is the 33 landmarks in pixels, or null when no person was found. */
  process(xy: Pose | null, vis: readonly number[] | null, t: number): FrameResult {
    const res: FrameResult = {
      xy: null,
      visible: false,
      side: this.sides.side,
      angle: null,
      state: this.counter.state,
      count: this.counter.count,
      liveErrors: this.counter.state === 'ACTIVE' ? new Set(this.judge.flagged) : new Set(),
      messages: [],
      rep: null,
      features: null,
    }
    this.recorder.push(xy, vis, t)
    if (!xy || !vis) return this.missing(res, t)

    const side = this.sides.update(vis)
    const smooth = this.smooth(xy, t)
    res.xy = smooth
    res.side = side

    if (Math.min(...this.ex.required.map((j) => vis[idx(j, side)])) < VISIBLE) return this.missing(res, t)
    this.missingSince = null
    res.visible = true

    const [a, b, c] = this.ex.anglePoints.map((j) => smooth[idx(j, side)])
    const angle = jointAngle(a, b, c)
    res.angle = angle
    const event = this.counter.update(angle, t)

    if (event?.kind === 'started') this.judge.start(smooth, side)
    if (this.counter.state === 'ACTIVE') {
      for (const rule of this.judge.update(smooth)) res.messages.push([rule.weight, 'error', rule.message])
      res.liveErrors = new Set(this.judge.flagged)
    }

    if (event?.kind === 'completed') {
      const errors = this.judge.finish(event.rep)
      res.rep = this.session.add(event.rep, errors)
      res.features = this.repFeatures(event.rep.startT, event.rep.endT)
      if (errors.length) {
        this.correctStreak = 0
        const top = errors[0]
        if (!this.judge.flagged.has(top.id)) res.messages.push([top.weight, 'error', top.message]) // live ones were said already
      } else {
        this.correctStreak += 1
        res.messages.push([0, 'good', this.correctStreak % 3 === 0 ? this.messages.great : this.messages.good])
      }
      res.liveErrors = new Set(errors.map((e) => e.id))
    }

    res.state = this.counter.state
    res.count = this.counter.count
    return res
  }

  /** Never lets a problem in the AI features stop the session: the rep then simply has no model result. */
  private repFeatures(startT: number, endT: number): RepFeatures | null {
    try {
      return this.recorder.repDone(startT, endT)
    } catch {
      return null
    }
  }

  private smooth(xy: Pose, t: number): Pose {
    if (!this.filter) return xy
    const flat = this.filter.filter(xy.flat(), t)
    const out: Point[] = []
    for (let i = 0; i < flat.length; i += 2) out.push([flat[i], flat[i + 1]])
    return out
  }

  private missing(res: FrameResult, t: number): FrameResult {
    this.missingSince ??= t
    if (t - this.missingSince > MISSING_GRACE_S) res.messages.push([1, 'info', this.messages.notVisible])
    return res
  }
}

// Port of prototype/pt_demo/counter.py. Repetition counter: a two-state machine with two threshold lines
// (hysteresis).
//
//   REST --(angle passes the enter line)--> ACTIVE --(angle passes back over the exit line)--> REST (+1 rep)
//
// Between the two lines nothing changes, so jitter near one line cannot create fake reps. The rep's start
// time is the last moment the body was fully at rest, so the duration covers the whole movement.
//
// Two guards the prototype does not have, added after the first test on real people (3 December 2026), where one
// rep of elbow flexion was saved with a peak of 7°, which no elbow can reach:
// - an angle under MIN_ANGLE is a pose error (the limb pointing at the camera folds the 2-D angle) and is skipped;
// - the peak is the best angle held for PEAK_FRAMES frames in a row, so a one- or two-frame jump is not the peak.

/** Under this, three body points are almost on top of each other: a pose error, not a real joint angle. */
export const MIN_ANGLE = 20
/** A peak must last this many frames in a row. */
export const PEAK_FRAMES = 3

export type CounterState = 'REST' | 'ACTIVE'

export type RepStats = {
  startT: number
  startAngle: number
  peakT: number
  peakAngle: number
  endT: number
}

export const duration = (rep: RepStats) => rep.endT - rep.startT
export const rom = (rep: RepStats) => Math.abs(rep.peakAngle - rep.startAngle)

export type RepEvent = { kind: 'started' | 'completed' | 'ignored'; rep: RepStats }

export class RepCounter {
  state: CounterState = 'REST'
  count = 0
  current: RepStats | null = null
  private readonly sign: number
  private readonly enter: number
  private readonly exit: number
  private readonly minRepSeconds: number
  private restT: number | null = null
  private restAngle: number | null = null
  /** The last frames of the current rep (signed), to find a peak that lasted PEAK_FRAMES frames. */
  private recent: number[] = []

  constructor(direction: 'increase' | 'decrease', enterAngle: number, exitAngle: number, minRepSeconds: number) {
    this.minRepSeconds = minRepSeconds
    this.sign = direction === 'increase' ? 1 : -1
    this.enter = this.sign * enterAngle
    this.exit = this.sign * exitAngle
  }

  reset() {
    this.state = 'REST'
    this.count = 0
    this.current = null
    this.restT = null
    this.restAngle = null
    this.recent = []
  }

  update(angle: number, t: number): RepEvent | null {
    if (angle < MIN_ANGLE) return null
    const x = this.sign * angle
    if (this.state === 'REST') {
      if (x <= this.exit) {
        this.restT = t
        this.restAngle = angle
      }
      if (x > this.enter) {
        this.state = 'ACTIVE'
        this.current = {
          startT: this.restT ?? t,
          startAngle: this.restAngle ?? angle,
          peakT: t,
          peakAngle: angle,
          endT: 0,
        }
        this.recent = [x]
        return { kind: 'started', rep: this.current }
      }
      return null
    }

    const rep = this.current!
    this.recent.push(x)
    if (this.recent.length > PEAK_FRAMES) this.recent.shift()
    // the least extreme of the last frames: an angle counts as the peak only once it has lasted PEAK_FRAMES frames
    const held = this.recent.length === PEAK_FRAMES ? Math.min(...this.recent) : -Infinity
    if (held > this.sign * rep.peakAngle) {
      rep.peakAngle = this.sign * held
      rep.peakT = t
    }
    if (x < this.exit) {
      this.state = 'REST'
      this.current = null
      rep.endT = t
      this.restT = t
      this.restAngle = angle
      if (duration(rep) < this.minRepSeconds) return { kind: 'ignored', rep }
      this.count += 1
      return { kind: 'completed', rep }
    }
    return null
  }
}

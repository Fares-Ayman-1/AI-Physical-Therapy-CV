// Port of prototype/pt_demo/counter.py. Repetition counter: a two-state machine with two threshold lines
// (hysteresis).
//
//   REST --(angle passes the enter line)--> ACTIVE --(angle passes back over the exit line)--> REST (+1 rep)
//
// Between the two lines nothing changes, so jitter near one line cannot create fake reps. The rep's start
// time is the last moment the body was fully at rest, so the duration covers the whole movement.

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
  }

  update(angle: number, t: number): RepEvent | null {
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
        return { kind: 'started', rep: this.current }
      }
      return null
    }

    const rep = this.current!
    if (x > this.sign * rep.peakAngle) {
      rep.peakAngle = angle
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

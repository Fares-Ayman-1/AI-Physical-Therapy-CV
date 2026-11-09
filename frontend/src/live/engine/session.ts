// Port of prototype/pt_demo/session.py. Per-rep results and the session score sent to the API.
import type { RepStats } from './counter'
import { duration, rom } from './counter'
import type { ErrorRule, Exercise } from './exercise'
import { targetRom } from './exercise'
import { repScore } from './rules'

export type RepResult = {
  number: number
  /** The set this rep belongs to (1, 2...), and its number inside the set. */
  setNo: number
  repNo: number
  startAngle: number
  peakAngle: number
  rom: number
  durationS: number
  errors: string[]
  score: number
}

export const isCorrect = (r: RepResult) => r.errors.length === 0

const round = (x: number, digits: number) => Math.round(x * 10 ** digits) / 10 ** digits

export class Session {
  reps: RepResult[] = []
  setNo = 1
  private readonly ex: Exercise

  constructor(ex: Exercise) {
    this.ex = ex
  }

  add(rep: RepStats, errors: ErrorRule[]): RepResult {
    const result: RepResult = {
      number: this.reps.length + 1,
      setNo: this.setNo,
      repNo: this.reps.filter((r) => r.setNo === this.setNo).length + 1,
      startAngle: round(rep.startAngle, 1),
      peakAngle: round(rep.peakAngle, 1),
      rom: round(rom(rep), 1),
      durationS: round(duration(rep), 2),
      errors: errors.map((e) => e.id),
      score: repScore(this.ex, errors),
    }
    this.reps.push(result)
    return result
  }

  get correctCount() {
    return this.reps.filter(isCorrect).length
  }

  /** 0-100: range reached 35%, correct reps 35%, even tempo 15%, stability (no live mistakes) 15%. */
  score(): number {
    const n = this.reps.length
    if (n === 0) return 0
    const romAchievement = mean(this.reps.map((r) => Math.min(1, r.rom / targetRom(this.ex))))
    const correctRatio = this.correctCount / n
    const durations = this.reps.map((r) => r.durationS)
    const tempo = n > 1 ? Math.min(1, Math.max(0, 1 - std(durations) / mean(durations))) : 1
    const live = new Set(this.ex.errors.filter((e) => e.type === 'metric_max').map((e) => e.id))
    const stability = this.reps.filter((r) => !r.errors.some((e) => live.has(e))).length / n
    return round(100 * (0.35 * romAchievement + 0.35 * correctRatio + 0.15 * tempo + 0.15 * stability), 1)
  }

  bestPeak(): number | null {
    if (!this.reps.length) return null
    const best = this.reps.reduce((a, b) => (b.rom > a.rom ? b : a))
    return best.peakAngle
  }
}

const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length
const std = (xs: number[]) => {
  const m = mean(xs)
  return Math.sqrt(mean(xs.map((x) => (x - m) ** 2)))
}

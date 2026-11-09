// Port of prototype/pt_demo/filters.py. One-Euro filter (Casiez et al., CHI 2012): smooths a lot when the
// body moves slowly, little when it moves fast. Works on a flat list of numbers (all landmark coordinates).

export class OneEuroFilter {
  private x: number[] | null = null
  private dx: number[] | null = null
  private t = 0

  private readonly minCutoff: number
  private readonly beta: number
  private readonly dCutoff: number

  constructor(minCutoff = 1.2, beta = 0.01, dCutoff = 1.0) {
    this.minCutoff = minCutoff
    this.beta = beta
    this.dCutoff = dCutoff
  }

  reset() {
    this.x = null
    this.dx = null
  }

  private static alpha(cutoff: number, dt: number) {
    const tau = 1 / (2 * Math.PI * cutoff)
    return 1 / (1 + tau / dt)
  }

  /** Filter the values `x` observed at time `t` (seconds). */
  filter(x: readonly number[], t: number): number[] {
    if (this.x === null || this.dx === null || this.x.length !== x.length) {
      this.x = [...x]
      this.dx = x.map(() => 0)
      this.t = t
      return [...x]
    }
    const dt = Math.max(t - this.t, 1e-3)
    const aD = OneEuroFilter.alpha(this.dCutoff, dt)
    const out = new Array<number>(x.length)
    for (let i = 0; i < x.length; i++) {
      const dxHat = aD * ((x[i] - this.x[i]) / dt) + (1 - aD) * this.dx[i]
      const a = OneEuroFilter.alpha(this.minCutoff + this.beta * Math.abs(dxHat), dt)
      out[i] = a * x[i] + (1 - a) * this.x[i]
      this.dx[i] = dxHat
    }
    this.x = out
    this.t = t
    return [...out]
  }
}

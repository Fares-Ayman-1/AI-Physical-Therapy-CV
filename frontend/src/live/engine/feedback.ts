// Port of prototype/pt_demo/feedback.py. One message at a time, most important first, with a cool-down.
// Speaking is up to the caller (onShow), so this stays testable without a browser.

export const COOLDOWN_S = 2.5 // a message stays at least this long unless something more important comes
export const SHOW_S = 2.5 // how long a message stays on screen
export const REPEAT_GAP_S = 6.0 // the same sentence is not repeated within 6 seconds
export const PENDING_MAX_S = 2.0 // a waiting message is dropped if it could not be shown within 2 seconds

export type MessageKind = 'error' | 'good' | 'info'
/** A candidate message: [priority, kind, text]. */
export type Candidate = readonly [number, MessageKind, string]

export class Feedback {
  private text = ''
  private kind: MessageKind = 'info'
  private priority = -1
  private shownAt = -1e9
  private pending: { candidate: Candidate; since: number } | null = null
  private history = new Map<string, number>()
  private readonly onShow?: (text: string, kind: MessageKind) => void

  constructor(onShow?: (text: string, kind: MessageKind) => void) {
    this.onShow = onShow
  }

  /** Call every frame with the new candidate messages. */
  offer(candidates: readonly Candidate[], now: number) {
    if (candidates.length) {
      const best = candidates.reduce((a, b) => (b[0] > a[0] ? b : a))
      if (!this.pending || best[0] > this.pending.candidate[0]) this.pending = { candidate: best, since: now }
    }
    if (!this.pending) return
    const [priority, kind, text] = this.pending.candidate
    if (now - this.pending.since > PENDING_MAX_S) {
      this.pending = null
      return
    }
    if (now - this.shownAt < COOLDOWN_S && priority <= this.priority) return // what is shown is at least as important
    this.pending = null
    if (now - (this.history.get(text) ?? -1e9) < REPEAT_GAP_S) return
    this.text = text
    this.kind = kind
    this.priority = priority
    this.shownAt = now
    this.history.set(text, now)
    this.onShow?.(text, kind)
  }

  current(now: number): { text: string; kind: MessageKind } | null {
    return now - this.shownAt <= SHOW_S ? { text: this.text, kind: this.kind } : null
  }
}

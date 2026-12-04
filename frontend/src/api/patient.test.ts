import { describe, expect, it } from 'vitest'

import type { SessionReport } from './patient'
import { waitingForAiSummary } from './patient'

const NOW = Date.parse('2026-12-04T10:00:00Z')
const report = (generatedBy: string, endedSecondsAgo: number) =>
  ({
    ended_at: new Date(NOW - endedSecondsAgo * 1000).toISOString(),
    summary: { lang: 'en', body: 'Text', generated_by: generatedBy },
  }) as SessionReport

describe('waitingForAiSummary', () => {
  it('asks again while a new session still has the template summary', () => {
    expect(waitingForAiSummary(report('summary-template-v1', 5), NOW)).toBe(true)
  })
  it('stops once the AI summary is there', () => {
    expect(waitingForAiSummary(report('claude-haiku-5-5 · summary-prompt-v1', 5), NOW)).toBe(false)
  })
  it('stops a minute after the session: the template is the final summary', () => {
    expect(waitingForAiSummary(report('summary-template-v1', 61), NOW)).toBe(false)
  })
  it('does nothing without a report', () => {
    expect(waitingForAiSummary(undefined, NOW)).toBe(false)
  })
})

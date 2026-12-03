// Number and text helpers shared by the patient pages.
import { useTranslation } from 'react-i18next'

import { formatNumber } from '../../i18n/format'
import { useLang } from '../../i18n/useLang'

/** "105°" in the page's language (kept left to right inside Arabic text). */
export function useAngle() {
  const { t } = useTranslation()
  const lang = useLang()
  return (value: number | null | undefined) =>
    value === null || value === undefined ? '–' : t('units.degrees', { value: formatNumber(Math.round(value), lang) })
}

/** "Good morning" / "Good afternoon" / "Good evening" for the local time of day. */
export function greetingKey(now = new Date()): string {
  const h = now.getHours()
  return h < 12 ? 'patient.today.morning' : h < 17 ? 'patient.today.afternoon' : 'patient.today.evening'
}

export const firstName = (fullName: string) => fullName.split(/\s+/).filter((w) => !w.endsWith('.'))[0] ?? fullName

/** Who wrote a session summary: the template ("summary-template-…") or the language model (its model and prompt). */
export const writtenKey = (generatedBy: string | undefined) =>
  !generatedBy || generatedBy.startsWith('summary-template') ? 'patient.summary.written' : 'patient.summary.writtenAi'

export const STOP_PAIN = 7

/** "none" 0, "mild" 1-3, "moderate" 4-6, "severe" 7-10 (the bands on the design's scale). */
export const painBand = (pain: number) => (pain === 0 ? 'none' : pain <= 3 ? 'mild' : pain <= 6 ? 'moderate' : 'severe')

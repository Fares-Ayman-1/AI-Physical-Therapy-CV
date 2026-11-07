// Numbers and dates always go through Intl with the page language. Digits are Western (0-9) in both
// languages, as in the exercise files and the designs (SPEC decision), so Arabic uses the "latn" numbering system.
import type { Lang } from './config'

const LOCALE: Record<Lang, string> = { en: 'en-GB', ar: 'ar-EG-u-nu-latn' }

export const locale = (lang: Lang) => LOCALE[lang]

export function formatNumber(value: number, lang: Lang, options?: Intl.NumberFormatOptions): string {
  return new Intl.NumberFormat(LOCALE[lang], options).format(value)
}

/** 89 gives "89%" (the API sends percentages as 0-100). */
export function formatPercent(value: number, lang: Lang): string {
  return new Intl.NumberFormat(LOCALE[lang], { style: 'percent', maximumFractionDigits: 0 }).format(value / 100)
}

export function formatDate(value: Date | string, lang: Lang, options: Intl.DateTimeFormatOptions = { dateStyle: 'medium' }): string {
  return new Intl.DateTimeFormat(LOCALE[lang], options).format(typeof value === 'string' ? new Date(value) : value)
}

export function formatTime(value: Date | string, lang: Lang): string {
  return formatDate(value, lang, { hour: '2-digit', minute: '2-digit' })
}

/** Arabic-Indic (٠-٩) and Persian (۰-۹) digits typed on Egyptian keyboards become 0-9 before validation. */
export function normaliseDigits(text: string): string {
  return text.replace(/[\u0660-\u0669\u06F0-\u06F9]/g, (d) => String((d.charCodeAt(0) & 0xf) % 10))
}

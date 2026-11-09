// "Today 08:42", "Yesterday 16:20", "3 days ago", or a date: how recent a session or an alert is.
import type { TFunction } from 'i18next'

import type { Lang } from '../../i18n/config'
import { formatDate, formatTime, locale } from '../../i18n/format'

const dayStart = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()

export function whenText(iso: string, lang: Lang, t: TFunction, now: Date): string {
  const at = new Date(iso)
  const days = Math.round((dayStart(now) - dayStart(at)) / 86_400_000)
  if (days <= 0) return t('therapist.todayAt', { time: formatTime(at, lang) })
  if (days === 1) return t('therapist.yesterdayAt', { time: formatTime(at, lang) })
  if (days < 7) return new Intl.RelativeTimeFormat(locale(lang), { numeric: 'auto' }).format(-days, 'day')
  return formatDate(at, lang, { day: 'numeric', month: 'short' })
}

// Placeholder brand: a stick figure with joint dots and the amber angle arc (TODO-PRODUCTION item 4).
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

type Props = {
  to?: string
  onDark?: boolean
  /** Show the words "AI Physical Therapy" next to the mark. */
  wordmark?: boolean
  size?: number
}

export function BrandMark({ to, onDark = false, wordmark = true, size = 36 }: Props) {
  const { t } = useTranslation()
  const mark = (
    <svg className="brand__mark" width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect className="brand__mark-bg" width="32" height="32" rx="8" />
      <g className="figure-bone" strokeWidth="2" strokeLinecap="round" fill="none">
        <circle cx="16" cy="7" r="2.5" />
        <path d="M16 10v9M10 13l6 2 6-2M16 19l-4 7M16 19l5 6" />
      </g>
      <path className="figure-arc" d="M19.5 22.5a4 4 0 0 0 2.5-2" strokeWidth="2" strokeLinecap="round" fill="none" />
    </svg>
  )
  const content = (
    <>
      {mark}
      {wordmark ? <span className="brand__name" lang="en" dir="ltr">{t('app.name')}</span> : <span className="sr-only">{t('app.name')}</span>}
    </>
  )
  const className = `brand${onDark ? ' brand--on-dark' : ''}`
  return to ? <Link to={to} className={className}>{content}</Link> : <span className={className}>{content}</span>
}

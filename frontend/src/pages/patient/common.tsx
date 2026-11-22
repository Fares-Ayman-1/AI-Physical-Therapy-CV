// Small pieces the patient pages share: a page bar with a back or close link, the loading / error states
// of a data view, the repetition strip, and number helpers.
import type { UseQueryResult } from '@tanstack/react-query'
import { ArrowLeft, LoaderCircle, RefreshCw, TriangleAlert, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import type { Lang } from '../../i18n/config'
import { formatNumber } from '../../i18n/format'

export function PageBar({ to, close = false, title, subtitle, end }: {
  to: string
  close?: boolean
  title: string
  subtitle?: string
  end?: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <header className="pt-bar">
      <Link to={to} className="pt-bar__back">
        <Icon icon={close ? X : ArrowLeft} size={24} directional={!close} />
        <span className="sr-only">{close ? t('common.close') : t('common.back')}</span>
      </Link>
      <div className="pt-bar__titles">
        <p className="pt-bar__title">{title}</p>
        {subtitle ? <p className="pt-bar__subtitle">{subtitle}</p> : null}
      </div>
      <div className="pt-bar__end">
        {end}
        <LanguageSwitch />
      </div>
    </header>
  )
}

/** Loading and error states for a data view; renders children once the data is there. */
export function QueryView<T>({ query, children }: { query: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  const { t } = useTranslation()
  if (query.isPending) {
    return (
      <div className="pt-state" role="status">
        <Icon icon={LoaderCircle} className="spin" size={28} />
        <span>{t('app.loading')}</span>
      </div>
    )
  }
  if (query.isError) {
    return (
      <div className="pt-state pt-state--error" role="alert">
        <Icon icon={TriangleAlert} size={28} />
        <p>{t('patient.loadError')}</p>
        <Button variant="secondary" onClick={() => query.refetch()}>
          <Icon icon={RefreshCw} size={18} />
          {t('common.tryAgain')}
        </Button>
      </div>
    )
  }
  return <>{children(query.data)}</>
}

/** One square per repetition: green correct, red with a mistake. Words, not only colour, for screen readers. */
/** `form`: the AI model's form score of each rep (0-100), shown under its number when given. */
export function RepStrip({ reps, lang }: { reps: { n: number; correct: boolean; form?: number | null }[]; lang: Lang }) {
  const { t } = useTranslation()
  const withForm = reps.some((r) => r.form != null)
  return (
    <ol className={`rep-strip${withForm ? ' rep-strip--form' : ''}`} aria-label={t('patient.repStrip')}>
      {reps.map((r) => (
        <li key={r.n} className={`rep-strip__rep${r.correct ? '' : ' rep-strip__rep--wrong'}`}>
          <span aria-hidden="true">{formatNumber(r.n, lang)}</span>
          {r.form != null ? (
            <span className="rep-strip__form">
              <span className="sr-only">{t('patient.summary.aiFormRep')} </span>
              {formatNumber(Math.round(r.form), lang)}
            </span>
          ) : null}
          <span className="sr-only">
            {t('patient.repLabel', { n: formatNumber(r.n, lang) })} {r.correct ? t('patient.correct') : t('patient.formAlert')}
          </span>
        </li>
      ))}
    </ol>
  )
}

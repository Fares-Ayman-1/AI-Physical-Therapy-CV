// T1 Dashboard (design/screens/therapist/01-dashboard): today's numbers, the alerts that need attention,
// recent sessions, the exercises with the most mistakes, adherence by patient.
import { Activity, ArrowRight, BellRing, ChevronRight, ClipboardCheck, Users, Video } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import type { Dashboard as DashboardData } from '../../api/therapist'
import { useDashboard } from '../../api/therapist'
import { useAuth } from '../../auth/context'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { formatDate, formatNumber, formatPercent } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from '../patient/common'
import { greetingKey } from '../patient/helpers'
import { Avatar, Metric, RuleIcon, TherapistPrivacy } from './common'
import { whenText } from './time'
import './therapist.css'

export function Dashboard() {
  const { t } = useTranslation()
  const dashboard = useDashboard()
  usePageTitle(t('pages.dashboard'))
  return <QueryView query={dashboard}>{(data) => <DashboardView data={data} />}</QueryView>
}

function DashboardView({ data }: { data: DashboardData }) {
  const { t } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const [now] = useState(() => new Date())
  const name = auth.status === 'signedIn' ? auth.user.full_name.split(/\s+/).slice(0, 2).join(' ') : ''
  const pct = (n: number | null) => (n === null ? '–' : formatPercent(n, lang))
  const patient = (id: string) => localeHref(`/therapist/patients/${id}`, lang)

  return (
    <div className="tp enter">
      <header className="tp-head">
        <div className="tp-head__text">
          <h1>{t(greetingKey(now).replace('patient.today', 'therapist.dashboard'), { name })}</h1>
          <p>{formatDate(now, lang, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</p>
        </div>
        <div className="tp-head__actions">
          <Button to={localeHref('/therapist/patients?add=1', lang)}>{t('therapist.patients.add')}</Button>
        </div>
      </header>

      <section className="tp-metrics" aria-label={t('therapist.dashboard.today')}>
        <Metric label={t('therapist.dashboard.active')} value={formatNumber(data.active_patients, lang)} icon={Users} />
        <Metric
          label={t('therapist.dashboard.adherence')}
          value={pct(data.adherence)}
          icon={ClipboardCheck}
          sub={t('therapist.dashboard.adherenceSub')}
          tone={data.adherence !== null && data.adherence < 80 ? 'warn' : undefined}
        />
        <Metric label={t('therapist.dashboard.sessionsToday')} value={formatNumber(data.sessions_today, lang)} icon={Video} />
        <Metric
          label={t('therapist.dashboard.openAlerts')}
          value={formatNumber(data.open_alerts, lang)}
          icon={BellRing}
          tone={data.open_alerts ? 'error' : undefined}
          sub={data.open_alerts ? t('therapist.dashboard.needsReview') : t('therapist.dashboard.allClear')}
        />
      </section>

      <div className="tp-grid">
        <section className="tp-card card" aria-labelledby="attention-title">
          <div className="tp-card__head">
            <h2 id="attention-title">{t('therapist.dashboard.attention', { count: data.attention.length })}</h2>
            <Link className="tp-link" to={localeHref('/therapist/alerts', lang)}>
              {t('therapist.dashboard.allAlerts')}
              <Icon icon={ChevronRight} size={16} directional />
            </Link>
          </div>
          {data.attention.length === 0 ? (
            <p className="tp-empty">{t('therapist.dashboard.noAttention')}</p>
          ) : (
            <ul className="tp-alert-list">
              {data.attention.map((a) => (
                <li key={a.id} className={`tp-alert-row tp-alert-row--${a.severity}`}>
                  <RuleIcon code={a.rule_code} severity={a.severity} />
                  <div className="tp-alert-row__body">
                    <p className="tp-alert-row__title">
                      <bdi className="tp-strong">{a.patient_name}</bdi>
                      <span className={`tp-rule tp-rule--${a.severity}`}>{a.rule_name}</span>
                    </p>
                    <p>{a.message}</p>
                    <p className="tp-muted">{whenText(a.created_at, lang, t, now)}</p>
                  </div>
                  <Button to={patient(a.patient_id)} variant={a.severity === 'high' ? 'primary' : 'secondary'} className="tp-btn-sm">
                    {t('therapist.dashboard.review')}
                    <Icon icon={ArrowRight} size={16} directional />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="tp-card card" aria-labelledby="mistakes-title">
          <div className="tp-card__head">
            <h2 id="mistakes-title">{t('therapist.dashboard.mistakes')}</h2>
          </div>
          <p className="tp-muted">{t('therapist.dashboard.mistakesSub')}</p>
          {data.most_mistakes.length === 0 ? (
            <p className="tp-empty">{t('therapist.dashboard.noSessions')}</p>
          ) : (
            <ul className="tp-bars">
              {data.most_mistakes.map((m) => (
                <li key={m.exercise_code}>
                  <div className="tp-bars__row">
                    <span className="tp-strong">{m.exercise_name}</span>
                    <span>{t('therapist.dashboard.errorRate', { rate: formatPercent(m.reps_with_mistakes, lang) })}</span>
                  </div>
                  <span className="tp-track" aria-hidden="true">
                    <span className="tp-fill tp-fill--error" style={{ transform: `scaleX(${Math.min(1, m.reps_with_mistakes / 100)})` }} />
                  </span>
                  {m.most_common ? <p className="tp-muted">{t('therapist.dashboard.mostCommon', { mistake: m.most_common })}</p> : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="tp-card card" aria-labelledby="recent-title">
        <div className="tp-card__head">
          <h2 id="recent-title">{t('therapist.dashboard.recent')}</h2>
        </div>
        {data.recent_sessions.length === 0 ? (
          <p className="tp-empty">{t('therapist.dashboard.noSessions')}</p>
        ) : (
          <table className="tp-table">
            <thead>
              <tr>
                <th scope="col">{t('therapist.table.patient')}</th>
                <th scope="col">{t('therapist.table.exercise')}</th>
                <th scope="col">{t('therapist.table.reps')}</th>
                <th scope="col">{t('therapist.table.accuracy')}</th>
                <th scope="col">{t('therapist.table.pain')}</th>
                <th scope="col">{t('therapist.table.time')}</th>
                <th scope="col">
                  <span className="sr-only">{t('therapist.table.action')}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.recent_sessions.map((s) => (
                <tr key={s.session_id}>
                  <td data-label={t('therapist.table.patient')}>
                    <Link className="tp-person" to={patient(s.patient_id)}>
                      <Avatar name={s.patient_name} />
                      <bdi>{s.patient_name}</bdi>
                    </Link>
                  </td>
                  <td data-label={t('therapist.table.exercise')}>{s.exercise_name}</td>
                  <td data-label={t('therapist.table.reps')} className="tp-num">
                    {formatNumber(s.reps_correct, lang)}/{formatNumber(s.reps_total, lang)}
                  </td>
                  <td data-label={t('therapist.table.accuracy')}>
                    <span className={`tp-score${s.score < 70 ? ' tp-score--low' : ''}`}>{formatPercent(s.score, lang)}</span>
                  </td>
                  <td data-label={t('therapist.table.pain')} className={s.pain !== null && s.pain >= 7 ? 'tp-pain-high' : ''}>
                    {s.pain === null ? '–' : t('patient.outOf10', { n: formatNumber(s.pain, lang) })}
                  </td>
                  <td data-label={t('therapist.table.time')}>{whenText(s.started_at, lang, t, now)}</td>
                  <td>
                    <Link className="tp-link" to={localeHref(`/therapist/sessions/${s.session_id}`, lang)}>
                      {t('therapist.dashboard.report')}
                      <Icon icon={ChevronRight} size={16} directional />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="tp-card card" aria-labelledby="adherence-title">
        <div className="tp-card__head">
          <h2 id="adherence-title">{t('therapist.dashboard.byPatient')}</h2>
          <Icon icon={Activity} size={20} />
        </div>
        <ul className="tp-bars tp-bars--grid">
          {data.adherence_by_patient.map((p) => (
            <li key={p.patient_id}>
              <div className="tp-bars__row">
                <Link to={patient(p.patient_id)}>
                  <bdi>{p.patient_name}</bdi>
                </Link>
                <span>{pct(p.adherence)}</span>
              </div>
              <span className="tp-track" aria-hidden="true">
                <span
                  className={`tp-fill${p.adherence !== null && p.adherence < 60 ? ' tp-fill--error' : p.adherence !== null && p.adherence < 80 ? ' tp-fill--warn' : ''}`}
                  style={{ transform: `scaleX(${Math.min(1, (p.adherence ?? 0) / 100)})` }}
                />
              </span>
            </li>
          ))}
        </ul>
      </section>

      <TherapistPrivacy />
    </div>
  )
}

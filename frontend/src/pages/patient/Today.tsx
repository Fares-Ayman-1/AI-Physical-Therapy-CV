// P2 Today (design/screens/patient/02-today): this week's adherence, today's exercises from the plan, and
// the last session. Phone first; two columns on desktop.
import { Check, ChevronRight, ClipboardList, History, Play, Smartphone, Video } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import type { Plan, SessionItem, Today as TodayData, TodayExercise } from '../../api/patient'
import { useMySessions, usePlan, useToday } from '../../api/patient'
import { useAuth } from '../../auth/context'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { PrivacyNote } from '../../components/Notice'
import { StatusChip } from '../../components/StatusChip'
import type { Lang } from '../../i18n/config'
import { formatDate, formatNumber, formatPercent, formatTime } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from './common'
import { firstName, greetingKey, useAngle } from './helpers'
import './patient.css'

export function Today() {
  const { t } = useTranslation()
  const today = useToday()
  usePageTitle(t('pages.today'))
  return <QueryView query={today}>{(data) => <TodayView data={data} />}</QueryView>
}

function TodayView({ data }: { data: TodayData }) {
  const { t } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const plan = usePlan()
  const sessions = useMySessions(30)
  const name = auth.status === 'signedIn' ? firstName(auth.user.full_name) : ''
  const sideKey = `patient.side.${data.affected_side}`

  if (!data.plan_id) {
    return (
      <div className="pt-today enter">
        <h1 className="pt-title">{t(greetingKey(), { name })}</h1>
        <div className="pt-empty card">
          <Icon icon={ClipboardList} size={28} />
          <h2>{t('patient.today.noPlanTitle')}</h2>
          <p>{t('patient.today.noPlanBody', { therapist: data.therapist_name })}</p>
        </div>
      </div>
    )
  }

  const next = data.exercises.find((e) => !e.done_today)
  const doneCount = data.exercises.filter((e) => e.done_today).length

  return (
    <div className="pt-today enter">
      <header className="pt-today__head">
        <h1 className="pt-title">{t(greetingKey(), { name })}</h1>
        <p className="pt-today__meta">
          <span>{t('patient.today.week', { week: formatNumber(data.week ?? 1, lang), weeks: formatNumber(data.weeks ?? 1, lang) })}</span>
          <span aria-hidden="true">·</span>
          <span>{t('patient.today.condition', { side: t(sideKey), condition: data.condition })}</span>
          <span aria-hidden="true">·</span>
          <span>
            {t('patient.today.planBy')} <bdi>{data.therapist_name}</bdi>
          </span>
        </p>
      </header>

      <div className="pt-today__grid">
        <section className="pt-today__main" aria-labelledby="today-exercises">
          <div className="pt-section-head">
            <h2 id="today-exercises">{t('patient.today.exercises')}</h2>
            <p>
              {t('patient.today.counts', {
                done: formatNumber(doneCount, lang),
                left: formatNumber(data.exercises.length - doneCount, lang),
              })}
            </p>
          </div>
          {data.exercises.length === 0 ? (
            <div className="pt-empty card">
              <p>{t('patient.today.noExercises')}</p>
            </div>
          ) : (
            <ul className="pt-exercises">
              {data.exercises.map((ex) => (
                <ExerciseCard key={ex.plan_exercise_id} ex={ex} isNext={ex === next} />
              ))}
            </ul>
          )}
        </section>

        <aside className="pt-today__side">
          <WeekCard data={data} plan={plan.data ?? null} sessions={sessions.data?.data ?? []} lang={lang} />
          {data.last_session ? <LastSession last={data.last_session} today={data.date} lang={lang} /> : null}
          <div className="pt-privacy card">
            <PrivacyNote />
            <p className="pt-privacy__note">{t('app.disclaimer')}</p>
          </div>
        </aside>
      </div>
    </div>
  )
}

function ExerciseCard({ ex, isNext }: { ex: TodayExercise; isNext: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const guide = localeHref(`/patient/exercise/${ex.plan_exercise_id}`, lang)
  const dose = t('patient.today.dose', { sets: formatNumber(ex.sets, lang), reps: formatNumber(ex.reps, lang) })
  return (
    <li className={`pt-exercise card${isNext ? ' pt-exercise--next' : ''}`}>
      <div className="pt-exercise__body">
        <div className="pt-exercise__title">
          <h3>
            <Link to={guide}>{ex.exercise_name}</Link>
          </h3>
          {isNext ? <span className="pt-tag">{t('patient.today.nextUp')}</span> : null}
        </div>
        <p className="pt-exercise__dose">
          {dose}
          {ex.target_angle !== null ? ` · ${t('patient.today.target', { angle: angle(ex.target_angle) })}` : ''}
        </p>
        <div className="pt-exercise__chips">
          <span className="pt-chip">
            <Icon icon={ex.camera_view === 'side' ? Video : Smartphone} size={14} />
            {t(`patient.camera.${ex.camera_view}`)}
          </span>
          {ex.done_today ? (
            <StatusChip tone="good" label={t('patient.today.done', { score: formatPercent(ex.done_today.score, lang) })} />
          ) : isNext ? null : (
            <StatusChip tone="neutral" label={t('patient.today.notStarted')} />
          )}
        </div>
      </div>
      <div className="pt-exercise__action">
        {ex.done_today ? (
          <Link className="pt-link" to={localeHref(`/patient/session/${ex.done_today.session_id}`, lang)}>
            {t('patient.today.seeSummary')}
            <Icon icon={ChevronRight} size={18} directional />
          </Link>
        ) : (
          <Button to={guide} variant={isNext ? 'primary' : 'secondary'} size={isNext ? 'lg' : 'md'}>
            <Icon icon={Play} size={18} />
            {t('patient.today.start')}
          </Button>
        )}
      </div>
    </li>
  )
}

/** The 7 days of this plan week, a tick on every day with a session, and the planned-days bar. */
function WeekCard({ data, plan, sessions, lang }: { data: TodayData; plan: Plan | null; sessions: SessionItem[]; lang: Lang }) {
  const { t } = useTranslation()
  const toKey = (d: Date) => `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`
  const done = new Set(sessions.map((s) => toKey(new Date(s.started_at))))
  const todayKey = toKey(new Date(`${data.date}T12:00:00`))
  const days = plan
    ? Array.from({ length: 7 }, (_, i) => {
        const d = new Date(`${plan.start_date}T12:00:00`)
        d.setDate(d.getDate() + ((data.week ?? 1) - 1) * 7 + i)
        return d
      })
    : []
  const share = data.days_planned ? Math.min(1, data.days_done / data.days_planned) : 0
  return (
    <section className="pt-week card" aria-labelledby="week-title">
      <div className="pt-week__head">
        <h2 id="week-title">{t('patient.today.thisWeek')}</h2>
        <span className="pt-chip">{t('patient.today.goal', { days: formatNumber(data.days_planned, lang) })}</span>
      </div>
      {days.length ? (
        <ol className="pt-week__days">
          {days.map((d) => {
            const key = toKey(d)
            const isToday = key === todayKey
            const hasSession = done.has(key)
            return (
              <li key={key} className={`pt-day${isToday ? ' pt-day--today' : ''}${hasSession ? ' pt-day--done' : ''}`}>
                <span className="pt-day__name">{formatDate(d, lang, { weekday: 'short' })}</span>
                <span className="pt-day__mark">
                  {hasSession ? <Icon icon={Check} size={16} /> : formatNumber(d.getDate(), lang)}
                </span>
                <span className="sr-only">
                  {formatDate(d, lang, { weekday: 'long', day: 'numeric', month: 'long' })}:{' '}
                  {hasSession ? t('patient.today.dayDone') : t('patient.today.dayOpen')}
                </span>
              </li>
            )
          })}
        </ol>
      ) : null}
      <p className="pt-week__count">
        {t('patient.today.daysDone', { done: formatNumber(data.days_done, lang), planned: formatNumber(data.days_planned, lang) })}
      </p>
      <span className="pt-bar-track" aria-hidden="true">
        <span className="pt-bar-fill" style={{ transform: `scaleX(${share})` }} />
      </span>
    </section>
  )
}

function LastSession({ last, today, lang }: { last: NonNullable<TodayData['last_session']>; today: string; lang: Lang }) {
  const { t } = useTranslation()
  const when = new Date(last.started_at)
  const isToday = new Date(today + 'T12:00:00').toDateString() === when.toDateString()
  const day = isToday ? t('patient.today.todayAt', { time: formatTime(when, lang) }) : formatDate(when, lang, { weekday: 'short', day: 'numeric', month: 'short' })
  return (
    <section className="pt-last card" aria-labelledby="last-title">
      <p id="last-title" className="pt-kicker">
        <Icon icon={History} size={16} />
        {t('patient.today.lastSession', { when: day })}
      </p>
      <h3>{last.exercise_name}</h3>
      <p className="pt-muted">
        {t('patient.today.lastResult', { correct: formatNumber(last.reps_correct, lang), total: formatNumber(last.reps_total, lang) })}
        {last.pain !== null ? ` · ${t('patient.painOf10', { pain: formatNumber(last.pain, lang) })}` : ''}
      </p>
      <Link className="pt-link" to={localeHref(`/patient/session/${last.id}`, lang)}>
        {t('patient.today.seeSummary')}
        <Icon icon={ChevronRight} size={18} directional />
      </Link>
    </section>
  )
}

// T4 Patient profile (design/screens/therapist/04-patient-profile): the patient, their numbers over the weeks,
// the current plan, sessions and private notes. Tabs: Overview, Sessions, Plan, Notes. Loaded on its own
// (charts).
import { CalendarCheck, ChevronRight, Ruler, SquarePen, Target, TrendingUp, Video, Activity, Mail, Send } from 'lucide-react'
import type { FormEvent } from 'react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import type { SessionItem } from '../../api/patient'
import type { Patient, PlanOut } from '../../api/therapist'
import { resendInvitation, useAddNote, useNotes, usePatient, usePatientPlans, usePatientProgress, usePatientSessions } from '../../api/therapist'
import { Button } from '../../components/Button'
import { chartColors } from '../../components/chartColors'
import { AngleChart, SmallBars, TrendLine } from '../../components/charts'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import type { Lang } from '../../i18n/config'
import { formatDate, formatNumber, formatPercent, formatTime } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from '../patient/common'
import { painBand, useAngle } from '../patient/helpers'
import { Avatar, Metric, PatientStatusChip, TherapistPrivacy } from './common'
import './therapist.css'

type Tab = 'overview' | 'sessions' | 'plan' | 'notes'
const TABS: Tab[] = ['overview', 'sessions', 'plan', 'notes']

export default function PatientProfile() {
  const { id } = useParams()
  const patient = usePatient(id)
  return (
    <div className="tp enter">
      <QueryView query={patient}>{(p) => <Profile patient={p} />}</QueryView>
    </div>
  )
}

function Profile({ patient }: { patient: Patient }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [params, setParams] = useSearchParams()
  const tab = (TABS as string[]).includes(params.get('tab') ?? '') ? (params.get('tab') as Tab) : 'overview'
  const sessions = usePatientSessions(patient.id, 1)
  const [sent, setSent] = useState<'idle' | 'sent' | 'failed'>('idle')
  usePageTitle(patient.full_name)

  const facts = [
    patient.age !== null ? t('therapist.profile.age', { age: formatNumber(patient.age, lang) }) : null,
    t(`patient.side.${patient.affected_side}`),
    patient.condition,
  ].filter(Boolean)

  return (
    <>
      <nav className="tp-crumbs" aria-label={t('therapist.profile.crumbs')}>
        <Link to={localeHref('/therapist/patients', lang)}>{t('pages.patients')}</Link>
        <Icon icon={ChevronRight} size={14} directional />
        <bdi>{patient.full_name}</bdi>
      </nav>

      <header className="tp-profile card">
        <Avatar name={patient.full_name} tone={patient.status} />
        <div className="tp-profile__main">
          <div className="tp-profile__title">
            <h1>
              <bdi>{patient.full_name}</bdi>
            </h1>
            {patient.plan ? (
              <span className="tp-count">
                {t('therapist.patients.week', { week: formatNumber(patient.plan.week, lang), weeks: formatNumber(patient.plan.weeks, lang) })}
              </span>
            ) : null}
            <PatientStatusChip status={patient.status} />
          </div>
          <p className="tp-muted">{facts.join(' · ')}</p>
          <p className="tp-muted">
            <bdi dir="ltr">{patient.email}</bdi>
            {patient.phone ? (
              <>
                {' · '}
                <bdi dir="ltr">{patient.phone}</bdi>
              </>
            ) : null}
          </p>
        </div>
        <div className="tp-profile__actions">
          <Button to={localeHref(`/therapist/patients/${patient.id}/plan`, lang)}>
            <Icon icon={SquarePen} size={18} />
            {patient.plan ? t('therapist.profile.editPlan') : t('therapist.profile.buildPlan')}
          </Button>
        </div>
      </header>

      {patient.invitation_pending ? (
        <div className="tp-invite">
          <Notice icon={Mail} title={t('therapist.profile.invitedTitle')}>
            {t('therapist.profile.invitedBody')}
          </Notice>
          <Button
            variant="secondary"
            onClick={() => resendInvitation(patient.id).then(() => setSent('sent'), () => setSent('failed'))}
            disabled={sent === 'sent'}
          >
            <Icon icon={Send} size={16} directional />
            {sent === 'sent' ? t('therapist.profile.resent') : t('therapist.profile.resend')}
          </Button>
          {sent === 'failed' ? <Notice tone="error" live>{t('errors.generic')}</Notice> : null}
        </div>
      ) : null}

      <nav className="tp-tabs" aria-label={t('therapist.profile.sections')}>
        {TABS.map((k) => (
          <button
            key={k}
            type="button"
            className="tp-tab"
            aria-current={tab === k ? 'page' : undefined}
            onClick={() => setParams(k === 'overview' ? {} : { tab: k }, { replace: true })}
          >
            {t(`therapist.profile.tab_${k}`)}
            {k === 'sessions' && sessions.data ? <span className="tp-filter__n">{formatNumber(sessions.data.pagination.total, lang)}</span> : null}
          </button>
        ))}
      </nav>

      {tab === 'overview' ? <Overview patient={patient} /> : null}
      {tab === 'sessions' ? <SessionsTab patientId={patient.id} /> : null}
      {tab === 'plan' ? <PlanTab patient={patient} /> : null}
      {tab === 'notes' ? <NotesTab patientId={patient.id} /> : null}
      <TherapistPrivacy />
    </>
  )
}

function Overview({ patient }: { patient: Patient }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const progress = usePatientProgress(patient.id)
  const sessions = usePatientSessions(patient.id, 5)
  const plans = usePatientPlans(patient.id)
  const colors = useMemo(() => chartColors(), [])
  const rtl = lang === 'ar'
  const [code, setCode] = useState('')

  return (
    <QueryView query={progress}>
      {(data) => {
        const measured = data.exercises.filter((e) => e.weeks.some((w) => w.best_angle !== null))
        const exercise = measured.find((e) => e.code === code) ?? measured[0]
        const weeks = (exercise?.weeks ?? []).filter((w) => w.sessions > 0)
        const first = weeks.find((w) => w.best_angle !== null)
        const last = [...weeks].reverse().find((w) => w.best_angle !== null)
        const allWeeks = data.exercises.flatMap((e) => e.weeks)
        const byWeek = new Map<number, { scores: number[]; pains: number[] }>()
        for (const w of allWeeks) {
          const slot = byWeek.get(w.week_no) ?? { scores: [], pains: [] }
          if (w.avg_score !== null) slot.scores.push(w.avg_score)
          if (w.avg_pain !== null) slot.pains.push(w.avg_pain)
          byWeek.set(w.week_no, slot)
        }
        const avg = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null)
        const weekly = [...byWeek.entries()].sort((a, b) => a[0] - b[0]).map(([x, v]) => ({ x, score: avg(v.scores), pain: avg(v.pains) }))
        const scored = weekly.filter((w) => w.score !== null)
        const accuracyNow = scored.at(-1)?.score ?? null
        const accuracyGain = scored.length > 1 ? accuracyNow! - scored[0].score! : null
        const toTarget = exercise && exercise.target_angle !== null && last?.best_angle != null ? Math.abs(exercise.target_angle - last.best_angle) : null
        const weekLabel = (n: number) => t('patient.progress.weekShort', { n: formatNumber(n, lang) })
        const plan = plans.data?.data.find((p) => p.status === 'active') ?? null

        return (
          <>
            <section className="tp-metrics" aria-label={t('therapist.profile.tab_overview')}>
              <Metric
                label={t('therapist.table.adherence')}
                icon={CalendarCheck}
                value={patient.adherence === null ? '–' : formatPercent(patient.adherence, lang)}
                sub={t('therapist.profile.sessionsDone', { done: formatNumber(data.sessions_done, lang), planned: formatNumber(data.sessions_planned, lang) })}
              />
              <Metric
                label={exercise ? t('patient.progress.best', { exercise: exercise.name }) : t('patient.summary.best')}
                icon={Ruler}
                value={angle(last?.best_angle)}
                sub={toTarget !== null ? t('patient.progress.toTarget', { angle: angle(toTarget) }) : undefined}
              />
              <Metric
                label={t('patient.summary.accuracy')}
                icon={Target}
                value={accuracyNow === null ? '–' : formatPercent(accuracyNow, lang)}
                sub={accuracyGain !== null ? t('therapist.profile.sinceWeek1', { delta: `${accuracyGain >= 0 ? '+' : '−'}${formatPercent(Math.abs(accuracyGain), lang)}` }) : undefined}
              />
              <Metric
                label={t('patient.progress.pain')}
                icon={Activity}
                value={data.average_pain === null ? '–' : formatNumber(data.average_pain, lang, { maximumFractionDigits: 1 })}
                sub={data.average_pain !== null ? t(`patient.pain.band.${painBand(Math.round(data.average_pain))}`) : undefined}
                tone={data.average_pain !== null && data.average_pain >= 7 ? 'error' : undefined}
              />
            </section>

            {exercise ? (
              <section className="tp-card card" aria-labelledby="rom-title">
                <div className="tp-card__head">
                  <div>
                    <h2 id="rom-title">{t('therapist.profile.romTitle', { exercise: exercise.name })}</h2>
                    <p className="tp-muted">{t('therapist.profile.romSub')}</p>
                  </div>
                  {measured.length > 1 ? (
                    <label className="tp-sort">
                      <span>{t('patient.progress.exercise')}</span>
                      <select value={exercise.code} onChange={(e) => setCode(e.target.value)}>
                        {measured.map((e) => (
                          <option key={e.code} value={e.code}>
                            {e.name}
                          </option>
                        ))}
                      </select>
                    </label>
                  ) : null}
                </div>
                <div className="tp-chart" aria-hidden="true">
                  <AngleChart points={weeks.map((w) => ({ x: w.week_no, y: w.best_angle }))} target={exercise.target_angle} rtl={rtl} colors={colors} xLabel={weekLabel} yLabel={(v) => angle(v)} height={240} />
                </div>
                <table className="sr-only">
                  <caption>{t('therapist.profile.romTitle', { exercise: exercise.name })}</caption>
                  <tbody>
                    {weeks.map((w) => (
                      <tr key={w.week_no}>
                        <th scope="row">{weekLabel(w.week_no)}</th>
                        <td>{angle(w.best_angle)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {first && last && first !== last ? (
                  <p className="tp-muted">
                    <Icon icon={TrendingUp} size={16} />{' '}
                    {t('therapist.profile.romChange', { from: angle(first.best_angle), to: angle(last.best_angle), week: formatNumber(first.week_no, lang) })}
                  </p>
                ) : null}
              </section>
            ) : (
              <p className="tp-empty card">{t('therapist.profile.noSessions')}</p>
            )}

            <div className="tp-grid">
              <section className="tp-card card" aria-labelledby="acc-title">
                <h2 id="acc-title">{t('therapist.profile.accuracyTrend')}</h2>
                <p className="tp-metric__value">{accuracyNow === null ? '–' : formatPercent(accuracyNow, lang)}</p>
                <div className="tp-chart" aria-hidden="true">
                  <TrendLine points={scored.map((w) => ({ x: w.x, y: w.score }))} domain={[0, 100]} color={colors.good} rtl={rtl} height={110} />
                </div>
              </section>
              <section className="tp-card card" aria-labelledby="painw-title">
                <div className="tp-card__head">
                  <h2 id="painw-title">{t('patient.progress.painAfter')}</h2>
                  <span className="tp-rule tp-rule--high">{t('therapist.profile.painRule')}</span>
                </div>
                <div className="tp-chart" aria-hidden="true">
                  <SmallBars points={weekly.filter((w) => w.pain !== null).map((w) => ({ x: w.x, y: w.pain }))} domain={[0, 10]} color={colors.rom} rtl={rtl} height={110} />
                </div>
                <p className="tp-muted">{t('patient.progress.painScale')}</p>
              </section>
            </div>

            <div className="tp-grid tp-grid--wide-end">
              <section className="tp-card card" aria-labelledby="plan-title">
                <div className="tp-card__head">
                  <h2 id="plan-title">{t('therapist.profile.currentPlan')}</h2>
                  {plan ? <span className="tp-muted">{t('therapist.patients.week', { week: formatNumber(plan.current_week, lang), weeks: formatNumber(plan.weeks, lang) })}</span> : null}
                </div>
                {plan ? <PlanWeek plan={plan} week={plan.current_week} /> : <p className="tp-empty">{t('therapist.profile.noPlan')}</p>}
              </section>
              <section className="tp-card card" aria-labelledby="sess-title">
                <div className="tp-card__head">
                  <h2 id="sess-title">{t('therapist.dashboard.recent')}</h2>
                  <Link className="tp-link" to="?tab=sessions">
                    {t('therapist.profile.allSessions')}
                    <Icon icon={ChevronRight} size={16} directional />
                  </Link>
                </div>
                <QueryView query={sessions}>{(page) => <SessionTable rows={page.data} lang={lang} />}</QueryView>
              </section>
            </div>
          </>
        )
      }}
    </QueryView>
  )
}

function PlanWeek({ plan, week }: { plan: PlanOut; week: number }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const rows = plan.rows.filter((r) => r.week_no === week).sort((a, b) => a.sort_order - b.sort_order)
  if (!rows.length) return <p className="tp-empty">{t('therapist.profile.emptyWeek')}</p>
  return (
    <ul className="tp-plan-rows">
      {rows.map((r) => (
        <li key={r.id} className="tp-plan-row">
          <div className="tp-plan-row__head">
            <span className="tp-strong">{r.exercise_name}</span>
            {r.target_angle !== null ? <span className="pt-chip pt-chip--target">{t('patient.today.target', { angle: angle(r.target_angle) })}</span> : null}
          </div>
          <p className="tp-muted">
            {t('therapist.profile.dose', {
              sets: formatNumber(r.sets, lang),
              reps: formatNumber(r.reps, lang),
              days: formatNumber(r.days_per_week, lang),
            })}
          </p>
          <p className="tp-muted">
            <Icon icon={Video} size={14} /> {t(`patient.camera.${r.camera_view}`)} · {t(`patient.side.${r.side}`)}
          </p>
        </li>
      ))}
    </ul>
  )
}

function SessionTable({ rows, lang }: { rows: SessionItem[]; lang: Lang }) {
  const { t } = useTranslation()
  const angle = useAngle()
  if (!rows.length) return <p className="tp-empty">{t('therapist.profile.noSessions')}</p>
  return (
    <table className="tp-table">
      <thead>
        <tr>
          <th scope="col">{t('therapist.table.date')}</th>
          <th scope="col">{t('therapist.table.exercise')}</th>
          <th scope="col">{t('therapist.table.reps')}</th>
          <th scope="col">{t('therapist.table.best')}</th>
          <th scope="col">{t('therapist.table.accuracy')}</th>
          <th scope="col">{t('therapist.table.pain')}</th>
          <th scope="col">
            <span className="sr-only">{t('therapist.table.action')}</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((s) => (
          <tr key={s.id}>
            <td data-label={t('therapist.table.date')}>
              {formatDate(s.started_at, lang, { weekday: 'short', day: 'numeric', month: 'short' })}
              <span className="tp-muted tp-block">{formatTime(s.started_at, lang)}</span>
            </td>
            <td data-label={t('therapist.table.exercise')}>{s.exercise_name}</td>
            <td data-label={t('therapist.table.reps')} className="tp-num">
              {formatNumber(s.reps_correct, lang)}/{formatNumber(s.reps_total, lang)}
            </td>
            <td data-label={t('therapist.table.best')}>{angle(s.best_angle)}</td>
            <td data-label={t('therapist.table.accuracy')}>
              <span className={`tp-score${s.score < 70 ? ' tp-score--low' : ''}`}>{formatPercent(s.score, lang)}</span>
            </td>
            <td data-label={t('therapist.table.pain')} className={s.pain !== null && s.pain >= 7 ? 'tp-pain-high' : ''}>
              {s.pain === null ? '–' : t('patient.outOf10', { n: formatNumber(s.pain, lang) })}
            </td>
            <td>
              <Link className="tp-link" to={localeHref(`/therapist/sessions/${s.id}`, lang)}>
                {t('therapist.dashboard.report')}
                <Icon icon={ChevronRight} size={16} directional />
              </Link>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function SessionsTab({ patientId }: { patientId: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [offset, setOffset] = useState(0)
  const sessions = usePatientSessions(patientId, 20, offset)
  return (
    <section className="tp-card card">
      <QueryView query={sessions}>
        {(page) => (
          <>
            <SessionTable rows={page.data} lang={lang} />
            {page.pagination.total > 20 ? (
              <nav className="tp-pager" aria-label={t('therapist.patients.pages')}>
                <Button variant="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 20))}>
                  {t('therapist.patients.previous')}
                </Button>
                <Button variant="secondary" disabled={offset + 20 >= page.pagination.total} onClick={() => setOffset(offset + 20)}>
                  {t('therapist.patients.next')}
                </Button>
              </nav>
            ) : null}
          </>
        )}
      </QueryView>
    </section>
  )
}

function PlanTab({ patient }: { patient: Patient }) {
  const { t } = useTranslation()
  const lang = useLang()
  const plans = usePatientPlans(patient.id)
  return (
    <QueryView query={plans}>
      {(page) => {
        const plan = page.data.find((p) => p.status === 'active') ?? page.data.find((p) => p.status === 'draft')
        if (!plan) {
          return (
            <div className="tp-empty card">
              <p>{t('therapist.profile.noPlan')}</p>
              <Button to={localeHref(`/therapist/patients/${patient.id}/plan`, lang)}>{t('therapist.profile.buildPlan')}</Button>
            </div>
          )
        }
        return (
          <section className="tp-card card">
            <div className="tp-card__head">
              <h2>{t(`therapist.plan.status_${plan.status}`)}</h2>
              <span className="tp-muted">
                {t('therapist.plan.startsOn', { date: formatDate(plan.start_date, lang, { dateStyle: 'medium' }), weeks: formatNumber(plan.weeks, lang) })}
              </span>
            </div>
            {Array.from({ length: plan.weeks }, (_, i) => i + 1).map((w) => (
              <div key={w} className="tp-plan-week">
                <h3>
                  {t('patient.progress.weekShort', { n: formatNumber(w, lang) })}
                  {w === plan.current_week ? <span className="tp-count">{t('therapist.plan.current')}</span> : null}
                </h3>
                <PlanWeek plan={plan} week={w} />
              </div>
            ))}
          </section>
        )
      }}
    </QueryView>
  )
}

function NotesTab({ patientId }: { patientId: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const notes = useNotes(patientId)
  const add = useAddNote(patientId)
  const [body, setBody] = useState('')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!body.trim()) return
    add.mutate({ body: body.trim() }, { onSuccess: () => setBody('') })
  }

  return (
    <section className="tp-card card" aria-labelledby="notes-title">
      <h2 id="notes-title">{t('therapist.notes.title')}</h2>
      <p className="tp-muted">{t('therapist.notes.private')}</p>
      <form className="tp-note-form" onSubmit={submit}>
        <label className="sr-only" htmlFor="note-body">
          {t('therapist.notes.new')}
        </label>
        <textarea id="note-body" className="field__input" rows={3} maxLength={4000} value={body}
          placeholder={t('therapist.notes.placeholder')} onChange={(e) => setBody(e.target.value)} />
        <Button type="submit" loading={add.isPending} disabled={!body.trim()}>
          {t('therapist.notes.add')}
        </Button>
      </form>
      {add.isError ? <Notice tone="error" live>{t('errors.generic')}</Notice> : null}
      <QueryView query={notes}>
        {(page) =>
          page.data.length ? (
            <ul className="tp-notes">
              {page.data.map((n) => (
                <li key={n.id} className="tp-note">
                  <p className="tp-muted">
                    <bdi>{n.author_name}</bdi> · {formatDate(n.created_at, lang, { dateStyle: 'medium' })}
                    {n.session_id ? (
                      <>
                        {' · '}
                        <Link to={localeHref(`/therapist/sessions/${n.session_id}`, lang)}>{t('therapist.notes.session')}</Link>
                      </>
                    ) : null}
                  </p>
                  <p className="tp-note__body">{n.body}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="tp-empty">{t('therapist.notes.none')}</p>
          )
        }
      </QueryView>
    </section>
  )
}

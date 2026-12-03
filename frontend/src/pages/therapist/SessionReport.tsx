// T5 Session report (design/screens/therapist/05-session-report): one session in full: accuracy, reps, best
// angle against the target, pain, the peak angle of every repetition, the mistakes, the patient's summary,
// and a private note about this session. Loaded on its own (charts).
import { ChevronRight, Gauge, NotebookPen, TriangleAlert } from 'lucide-react'
import type { FormEvent } from 'react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'

import type { SessionReport as Report } from '../../api/patient'
import { useSessionReport } from '../../api/patient'
import { useAddNote } from '../../api/therapist'
import { Button } from '../../components/Button'
import { chartColors } from '../../components/chartColors'
import { RepBars } from '../../components/charts'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { StatusChip } from '../../components/StatusChip'
import { formatDate, formatNumber, formatPercent, formatTime } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from '../patient/common'
import { painBand, useAngle, writtenKey } from '../patient/helpers'
import { Metric, TherapistPrivacy } from './common'
import './therapist.css'

type RepFilter = 'all' | 'faults' | 'correct'

export default function SessionReport() {
  const { id } = useParams()
  const lang = useLang()
  const report = useSessionReport(id, lang)
  return (
    <div className="tp enter">
      <QueryView query={report}>{(r) => <ReportView report={r} />}</QueryView>
    </div>
  )
}

function ReportView({ report }: { report: Report }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const colors = useMemo(() => chartColors(), [])
  const [filter, setFilter] = useState<RepFilter>('all')
  const patientId = report.patient_id
  const addNote = useAddNote(patientId)
  const [note, setNote] = useState('')
  const [noteSaved, setNoteSaved] = useState(false)
  const when = formatDate(report.started_at, lang, { weekday: 'short', day: 'numeric', month: 'short' })
  usePageTitle(t('therapist.report.pageTitle', { exercise: report.exercise_name, when }))

  const reps = report.reps
  const faults = reps.filter((r) => !r.is_correct)
  const shown = filter === 'faults' ? faults : filter === 'correct' ? reps.filter((r) => r.is_correct) : reps
  const best = reps.find((r) => r.peak_angle === report.best_angle) ?? null
  // sessions recorded with the AI models have a quality per rep (older ones: null everywhere)
  const withAi = reps.some((r) => r.quality !== null)
  // models B and E (sessions from bundle models-2026-11-28 on): shown to the physiotherapist only
  const withB = reps.some((r) => r.ai_exercise !== null)
  const withE = reps.some((r) => r.confidence !== null)

  const saveNote = (e: FormEvent) => {
    e.preventDefault()
    if (!note.trim()) return
    addNote.mutate({ body: note.trim(), session_id: report.id }, { onSuccess: () => { setNote(''); setNoteSaved(true) } })
  }

  return (
    <>
      <nav className="tp-crumbs" aria-label={t('therapist.profile.crumbs')}>
        <Link to={localeHref('/therapist/patients', lang)}>{t('pages.patients')}</Link>
        <Icon icon={ChevronRight} size={14} directional />
        {patientId ? (
          <Link to={localeHref(`/therapist/patients/${patientId}`, lang)}>
            <bdi>{report.patient_name}</bdi>
          </Link>
        ) : null}
        <Icon icon={ChevronRight} size={14} directional />
        <span>{t('therapist.report.crumb', { when })}</span>
      </nav>

      <header className="tp-head">
        <div className="tp-head__text">
          <div className="tp-head__title">
            <h1>{report.exercise_name}</h1>
            <StatusChip tone={report.status === 'completed' ? 'good' : 'warn'} label={t(`therapist.report.status_${report.status}`)} />
          </div>
          <p>
            {t('therapist.report.meta', { when, time: formatTime(report.started_at, lang), minutes: formatNumber(report.minutes, lang), week: formatNumber(report.week_no, lang) })}
          </p>
        </div>
      </header>

      <section className="tp-metrics">
        <Metric label={t('patient.summary.accuracy')} value={formatPercent(report.score, lang)} tone={report.score < 70 ? 'warn' : undefined} />
        <Metric
          label={t('therapist.report.reps')}
          value={formatNumber(report.reps_total, lang)}
          sub={t('therapist.report.correctWrong', { correct: formatNumber(report.reps_correct, lang), wrong: formatNumber(report.reps_total - report.reps_correct, lang) })}
        />
        <Metric
          label={t('patient.summary.best')}
          value={angle(report.best_angle)}
          sub={
            report.target_angle !== null
              ? `${t('patient.today.target', { angle: angle(report.target_angle) })}${best ? ` · ${t('therapist.report.onRep', { n: formatNumber(best.rep, lang) })}` : ''}`
              : undefined
          }
        />
        <Metric
          label={t('patient.summary.pain')}
          value={report.pain === null ? '–' : t('patient.outOf10', { n: formatNumber(report.pain, lang) })}
          sub={report.pain !== null ? t(`patient.pain.band.${painBand(report.pain)}`) : t('therapist.report.noPain')}
          tone={report.pain !== null && report.pain >= 7 ? 'error' : undefined}
        />
        {report.clinical_score !== null && (
          <Metric
            label={t('therapist.report.clinical')}
            value={t('therapist.report.clinicalValue', { score: formatNumber(report.clinical_score, lang, { maximumFractionDigits: 1 }) })}
            sub={t('therapist.report.clinicalSub')}
          />
        )}
      </section>

      {reps.length ? (
        <section className="tp-card card" aria-labelledby="reps-chart-title">
          <div className="tp-card__head">
            <div>
              <h2 id="reps-chart-title">{t('therapist.report.chartTitle', { n: formatNumber(reps.length, lang) })}</h2>
              <p className="tp-muted">{t('therapist.report.chartSub')}</p>
            </div>
            <p className="pt-legend">
              <span className="pt-legend__good">{t('therapist.report.valid')}</span>
              <span className="pt-legend__bad">{t('therapist.report.fault')}</span>
            </p>
          </div>
          <div className="tp-chart" aria-hidden="true">
            <RepBars reps={reps.map((r) => ({ n: r.rep, angle: r.peak_angle, correct: r.is_correct }))} target={report.target_angle} rtl={lang === 'ar'} colors={colors} yLabel={(v) => angle(v)} />
          </div>
        </section>
      ) : null}

      <div className="tp-grid tp-grid--wide-start">
        <section className="tp-card card" aria-labelledby="reps-title">
          <div className="tp-card__head">
            <h2 id="reps-title">{t('therapist.report.repsTitle')}</h2>
            <div className="tp-filters" role="group" aria-label={t('therapist.report.filter')}>
              {(['all', 'faults', 'correct'] as const).map((f) => (
                <button key={f} type="button" className="tp-filter" aria-pressed={filter === f} onClick={() => setFilter(f)}>
                  {t(`therapist.report.filter_${f}`)}
                  <span className="tp-filter__n">
                    {formatNumber(f === 'all' ? reps.length : f === 'faults' ? faults.length : reps.length - faults.length, lang)}
                  </span>
                </button>
              ))}
            </div>
          </div>
          <table className="tp-table">
            <thead>
              <tr>
                <th scope="col">{t('therapist.report.rep')}</th>
                <th scope="col">{t('therapist.report.set')}</th>
                <th scope="col">{t('therapist.report.peak')}</th>
                {withAi && <th scope="col" title={t('therapist.report.aiFormHint')}>{t('therapist.report.aiForm')}</th>}
                {withB && <th scope="col" title={t('therapist.report.aiExerciseHint')}>{t('therapist.report.aiExercise')}</th>}
                {withE && <th scope="col" title={t('therapist.report.aiMovementHint')}>{t('therapist.report.aiMovement')}</th>}
                <th scope="col">{t('therapist.report.mistakes')}</th>
                <th scope="col">{t('therapist.table.status')}</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((r) => (
                <tr key={r.rep} className={r.is_correct ? '' : 'tp-row--fault'}>
                  <td data-label={t('therapist.report.rep')} className="tp-num">{formatNumber(r.rep, lang)}</td>
                  <td data-label={t('therapist.report.set')} className="tp-num">{formatNumber(r.set_no, lang)}</td>
                  <td data-label={t('therapist.report.peak')} className="tp-num">{angle(r.peak_angle)}</td>
                  {withAi && (
                    <td data-label={t('therapist.report.aiForm')} className="tp-num">
                      {r.quality === null ? '–' : formatNumber(Math.round(r.quality), lang)}
                    </td>
                  )}
                  {withB && (
                    <td data-label={t('therapist.report.aiExercise')}>
                      {r.ai_exercise === null || r.ai_exercise_p === null ? '–'
                        : `${t(`therapist.report.aiClasses.${r.ai_exercise}`)} · ${formatPercent(100 * r.ai_exercise_p, lang)}`}
                    </td>
                  )}
                  {withE && (
                    <td data-label={t('therapist.report.aiMovement')} className="tp-num">
                      {r.confidence === null ? '–' : formatNumber(Math.round(100 * r.confidence), lang)}
                    </td>
                  )}
                  <td data-label={t('therapist.report.mistakes')}>{r.mistakes.length ? r.mistakes.join(lang === 'ar' ? '، ' : ', ') : '–'}</td>
                  <td data-label={t('therapist.table.status')}>
                    <StatusChip tone={r.is_correct ? 'good' : 'error'} label={r.is_correct ? t('therapist.report.valid') : t('therapist.report.fault')} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <div className="tp-stack">
          <section className="tp-card card" aria-labelledby="mistakes-title">
            <h2 id="mistakes-title">{t('therapist.report.mistakeSummary')}</h2>
            {report.mistakes.length ? (
              <ul className="pt-mistakes">
                {report.mistakes.map((m) => (
                  <li key={m.code} className="pt-mistake">
                    <Icon icon={m.dimension === 'tempo' ? Gauge : TriangleAlert} size={18} />
                    <div>
                      <p className="pt-mistake__label">{m.label}</p>
                      <p>{t('patient.summary.mistakeReps', { count: m.count, reps: reps.filter((r) => r.mistakes.includes(m.label)).map((r) => formatNumber(r.rep, lang)).join(lang === 'ar' ? '، ' : ', ') })}</p>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="tp-empty">{t('therapist.report.noMistakes')}</p>
            )}
          </section>

          {report.summary ? (
            <section className="tp-card card" aria-labelledby="summary-title">
              <h2 id="summary-title">{t('therapist.report.patientSummary')}</h2>
              <p className="tp-muted">{t(writtenKey(report.summary.generated_by))}</p>
              <blockquote className="pt-quote" lang={report.summary.lang} dir={report.summary.lang === 'ar' ? 'rtl' : 'ltr'}>
                {report.summary.body}
              </blockquote>
            </section>
          ) : null}

          {patientId ? (
            <section className="tp-card card" aria-labelledby="note-title">
              <h2 id="note-title" className="pt-kicker-title">
                <Icon icon={NotebookPen} size={18} />
                {t('therapist.report.addNote')}
              </h2>
              <form className="tp-note-form" onSubmit={saveNote}>
                <label className="sr-only" htmlFor="session-note">
                  {t('therapist.notes.new')}
                </label>
                <textarea id="session-note" className="field__input" rows={3} maxLength={4000} value={note}
                  placeholder={t('therapist.notes.placeholder')} onChange={(e) => { setNote(e.target.value); setNoteSaved(false) }} />
                <Button type="submit" variant="secondary" loading={addNote.isPending} disabled={!note.trim()}>
                  {t('therapist.notes.add')}
                </Button>
              </form>
              {noteSaved ? <Notice tone="success" live>{t('therapist.notes.saved')}</Notice> : null}
              {addNote.isError ? <Notice tone="error" live>{t('errors.generic')}</Notice> : null}
            </section>
          ) : null}
        </div>
      </div>
      <TherapistPrivacy />
    </>
  )
}

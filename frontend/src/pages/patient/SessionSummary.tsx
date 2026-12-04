// P7 Session summary (design/screens/patient/07-session-summary): accuracy, reps, best angle against the
// target, pain, every repetition, what to work on, and the plain-language summary in either language.
import { ArrowRight, CircleCheck, Download, Gauge, Languages, Lightbulb, ShieldCheck, Sparkles, Trash2, TrendingDown, TrendingUp, TriangleAlert, Video } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router-dom'

import type { SessionReport } from '../../api/patient'
import { useMySessions, useSessionReport, useToday } from '../../api/patient'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import type { Lang } from '../../i18n/config'
import { formatDate, formatNumber, formatPercent } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import type { SessionVideo } from '../../live/recording'
import { forgetVideo, getVideo, saveVideo } from '../../live/recording'
import { usePageTitle } from '../../usePageTitle'
import { PageBar, QueryView, RepStrip } from './common'
import { painBand, useAngle, writtenKey } from './helpers'
import './patient.css'

export function SessionSummary() {
  const { t } = useTranslation()
  const lang = useLang()
  const { sessionId } = useParams()
  const report = useSessionReport(sessionId, lang)
  usePageTitle(t('patient.summary.pageTitle'))
  const today = localeHref('/patient/today', lang)
  return (
    <div className="pt-page">
      <PageBar to={today} close title={t('patient.summary.pageTitle')} />
      <main className="pt-narrow pt-summary enter">
        <QueryView query={report}>{(data) => <Summary report={data} />}</QueryView>
      </main>
      <div className="pt-sticky">
        <Button to={today} size="lg" block>
          {t('patient.backToToday')}
          <Icon icon={ArrowRight} directional />
        </Button>
      </div>
    </div>
  )
}

function Summary({ report }: { report: SessionReport }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const sessions = useMySessions(30)
  const today = useToday()
  const other: Lang = lang === 'en' ? 'ar' : 'en'
  const [summaryLang, setSummaryLang] = useState<Lang>(lang)
  const otherSummary = useSessionReport(summaryLang === lang ? undefined : report.id, summaryLang)
  const summary = summaryLang === lang ? report.summary : otherSummary.data?.summary
  const loadingOther = summaryLang !== lang && otherSummary.isPending

  // the same exercise's session before this one
  const previous = sessions.data?.data.find((s) => s.exercise_code === report.exercise_code && s.started_at < report.started_at)
  const delta = previous ? Math.round(report.score - previous.score) : null
  const when = formatDate(report.started_at, lang, { weekday: 'short', day: 'numeric', month: 'short' })
  // the AI model's form score (a trial): only sessions recorded with the model have one
  const forms = report.reps.map((r) => r.quality).filter((q): q is number => q !== null)
  const avgForm = forms.length ? forms.reduce((a, b) => a + b, 0) / forms.length : null

  return (
    <>
      <section className="pt-done card">
        <span className="pt-done__icon">
          <Icon icon={CircleCheck} size={26} />
        </span>
        <div>
          <h1>{report.status === 'completed' ? t('patient.summary.complete') : t('patient.summary.stopped')}</h1>
          <p className="pt-muted">
            {t('patient.summary.meta', { exercise: report.exercise_name, when, minutes: formatNumber(report.minutes, lang) })}
          </p>
        </div>
      </section>

      <section className="pt-score card" aria-labelledby="score-title">
        <p id="score-title" className="pt-kicker">{t('patient.summary.accuracy')}</p>
        <div className="pt-score__row">
          <strong className="pt-score__value">{formatPercent(report.score, lang)}</strong>
          {delta !== null && delta !== 0 ? (
            <span className={`pt-delta${delta > 0 ? ' pt-delta--up' : ' pt-delta--down'}`}>
              <Icon icon={delta > 0 ? TrendingUp : TrendingDown} size={16} />
              {t('patient.summary.vsLast', { delta: `${delta > 0 ? '+' : '−'}${formatPercent(Math.abs(delta), lang)}` })}
            </span>
          ) : null}
        </div>
        <div className="pt-tiles">
          <div className="pt-tile">
            <span className="pt-tile__label">{t('patient.summary.reps')}</span>
            <strong>{formatNumber(report.reps_total, lang)}</strong>
            <span className="pt-tile__sub pt-tile__sub--good">{t('patient.summary.correct', { n: formatNumber(report.reps_correct, lang) })}</span>
          </div>
          <div className="pt-tile">
            <span className="pt-tile__label">{t('patient.summary.best')}</span>
            <strong>{angle(report.best_angle)}</strong>
            {report.target_angle !== null ? (
              <span className="pt-tile__sub pt-tile__sub--target">{t('patient.today.target', { angle: angle(report.target_angle) })}</span>
            ) : null}
          </div>
          <div className="pt-tile">
            <span className="pt-tile__label">{t('patient.summary.pain')}</span>
            <strong>{report.pain === null ? '–' : t('patient.outOf10', { n: formatNumber(report.pain, lang) })}</strong>
            {report.pain !== null ? <span className="pt-tile__sub">{t(`patient.pain.band.${painBand(report.pain)}`)}</span> : null}
          </div>
        </div>
        {avgForm !== null ? (
          <p className="pt-ai-form" title={t('patient.summary.aiFormHint')}>
            <Icon icon={Sparkles} size={16} />
            <span>{t('patient.summary.aiForm', { score: formatNumber(Math.round(avgForm), lang) })}</span>
          </p>
        ) : null}
      </section>

      <VideoCard sessionId={report.id} />

      <section className="pt-block card" aria-labelledby="reps-title">
        <div className="pt-section-head">
          <h2 id="reps-title">{t('patient.summary.breakdown')}</h2>
          <p>{t('patient.summary.total', { n: formatNumber(report.reps_total, lang) })}</p>
        </div>
        <RepStrip reps={report.reps.map((r) => ({ n: r.rep, correct: r.is_correct, form: r.quality }))} lang={lang} />
        {avgForm !== null ? <p className="pt-muted">{t('patient.summary.aiFormRepsNote')}</p> : null}
        <p className="pt-legend">
          <span className="pt-legend__good">{t('patient.summary.legendGood', { n: formatNumber(report.reps_correct, lang) })}</span>
          <span className="pt-legend__bad">{t('patient.summary.legendBad', { n: formatNumber(report.reps_total - report.reps_correct, lang) })}</span>
        </p>
      </section>

      {report.mistakes.length ? (
        <section className="pt-block card" aria-labelledby="work-title">
          <h2 id="work-title" className="pt-kicker-title">
            <Icon icon={Lightbulb} size={20} />
            {t('patient.summary.workOn')}
          </h2>
          <ul className="pt-mistakes">
            {report.mistakes.map((m) => {
              const which = report.reps.filter((r) => r.mistakes.includes(m.label)).map((r) => formatNumber(r.rep, lang))
              return (
                <li key={m.code} className="pt-mistake">
                  <Icon icon={m.dimension === 'tempo' ? Gauge : TriangleAlert} size={18} />
                  <div>
                    <p className="pt-mistake__label">{m.label}</p>
                    <p>{t('patient.summary.mistakeReps', { count: m.count, reps: which.join(lang === 'ar' ? '، ' : ', ') })}</p>
                  </div>
                </li>
              )
            })}
          </ul>
        </section>
      ) : null}

      {summary || loadingOther ? (
        <section className="pt-block card" aria-labelledby="text-title">
          <h2 id="text-title">{t('patient.summary.yours')}</h2>
          <p className="pt-chip pt-chip--long">{t(writtenKey(summary?.generated_by ?? report.summary?.generated_by))}</p>
          <blockquote className="pt-quote" lang={summaryLang} dir={summaryLang === 'ar' ? 'rtl' : 'ltr'}>
            {summary?.body ?? t('app.loading')}
          </blockquote>
          <button type="button" className="pt-link pt-link--button" onClick={() => setSummaryLang(summaryLang === lang ? other : lang)}>
            <Icon icon={Languages} size={18} />
            {summaryLang === lang ? t(`patient.summary.readIn_${other}`) : t(`patient.summary.readIn_${lang}`)}
          </button>
        </section>
      ) : null}

      <p className="pt-sent">
        <Icon icon={ShieldCheck} size={18} />
        <span>{t('patient.summary.sent', { therapist: today.data?.therapist_name ?? '' })}</span>
      </p>
    </>
  )
}

/** The video of the session just done, if this phone recorded one: watch it, save it on the device, or delete it.
 *  It only exists in this visit's memory; it was never sent anywhere. */
function VideoCard({ sessionId }: { sessionId: string }) {
  const { t } = useTranslation()
  const [video, setVideo] = useState<SessionVideo | null>(() => getVideo(sessionId))
  const [saved, setSaved] = useState(false)
  const url = useMemo(() => (video ? URL.createObjectURL(video.blob) : null), [video])
  useEffect(() => () => {
    if (url) URL.revokeObjectURL(url)
  }, [url])
  if (!video || !url) return null
  const remove = () => {
    forgetVideo(sessionId)
    setVideo(null)
  }
  return (
    <section className="pt-block card pt-video" aria-labelledby="video-title">
      <h2 id="video-title" className="pt-kicker-title">
        <Icon icon={Video} size={20} />
        {t('patient.summary.video.title')}
      </h2>
      <p className="pt-muted">{t('patient.summary.video.body')}</p>
      <video src={url} controls playsInline preload="metadata" />
      <div className="pt-video__actions">
        <Button onClick={() => { saveVideo(video); setSaved(true) }}>
          <Icon icon={Download} size={18} />
          {t('patient.summary.video.save')}
        </Button>
        <Button variant="secondary" onClick={remove}>
          <Icon icon={Trash2} size={18} />
          {t('patient.summary.video.delete')}
        </Button>
      </div>
      {saved ? <p className="pt-muted" role="status">{t('patient.summary.video.saved')}</p> : null}
    </section>
  )
}

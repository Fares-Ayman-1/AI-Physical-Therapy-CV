// P8 My progress (design/screens/patient/08-progress): sessions done, best angle over the weeks against the
// dashed target line, accuracy and pain, recent sessions. Loaded on its own: the chart library is large.
import { ChevronRight, Dumbbell } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import type { Progress as ProgressData, SessionItem } from '../../api/patient'
import { useMySessions, useProgress } from '../../api/patient'
import { Icon } from '../../components/Icon'
import { PrivacyNote } from '../../components/Notice'
import { SegmentedControl } from '../../components/SegmentedControl'
import type { Lang } from '../../i18n/config'
import { formatDate, formatNumber, formatPercent } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from './common'
import { painBand, useAngle } from './helpers'
import './patient.css'

type Range = 'recent' | 'all'

function chartColors() {
  const css = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback
  return {
    rom: read('--chart-rom', '#2F5E9E'),
    target: read('--chart-target', '#E9A25A'),
    score: read('--chart-score', '#1B2B4A'),
    pain: read('--chart-pain', '#B3261E'),
    grid: read('--chart-grid', '#E3E8EF'),
    muted: read('--color-muted', '#5A6577'),
  }
}

export default function Progress() {
  const { t } = useTranslation()
  const progress = useProgress()
  usePageTitle(t('pages.progress'))
  return <QueryView query={progress}>{(data) => <ProgressView data={data} />}</QueryView>
}

function ProgressView({ data }: { data: ProgressData }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const sessions = useMySessions(5)
  const [range, setRange] = useState<Range>('recent')
  const measured = data.exercises.filter((e) => e.weeks.some((w) => w.best_angle !== null))
  const [code, setCode] = useState(measured[0]?.code ?? '')
  const exercise = measured.find((e) => e.code === code) ?? measured[0]
  const colors = useMemo(() => chartColors(), [])
  const rtl = lang === 'ar'

  const weeks = (exercise?.weeks ?? []).filter((w) => w.sessions > 0)
  const shown = range === 'recent' ? weeks.slice(-4) : weeks
  const first = shown.find((w) => w.best_angle !== null)
  const last = [...shown].reverse().find((w) => w.best_angle !== null)
  const gain = first && last && first !== last ? (last.best_angle ?? 0) - (first.best_angle ?? 0) : null
  const toTarget =
    exercise && exercise.target_angle !== null && last && last.best_angle !== null ? Math.abs(exercise.target_angle - last.best_angle) : null
  const weekLabel = (n: number) => t('patient.progress.weekShort', { n: formatNumber(n, lang) })

  if (!data.sessions_done) {
    return (
      <div className="pt-progress enter">
        <h1 className="pt-title">{t('pages.progress')}</h1>
        <div className="pt-empty card">
          <Icon icon={Dumbbell} size={28} />
          <h2>{t('patient.progress.emptyTitle')}</h2>
          <p>{t('patient.progress.emptyBody')}</p>
        </div>
      </div>
    )
  }

  const scorePoints = shown.filter((w) => w.avg_score !== null)
  const painPoints = shown.filter((w) => w.avg_pain !== null)

  return (
    <div className="pt-progress enter">
      <header className="pt-progress__head">
        <div>
          <h1 className="pt-title">{t('pages.progress')}</h1>
          <p className="pt-lead">{range === 'recent' ? t('patient.progress.introRecent') : t('patient.progress.introAll')}</p>
        </div>
        <div className="pt-progress__range">
          <SegmentedControl
            legend={t('patient.progress.range')}
            name="range"
            value={range}
            onChange={setRange}
            options={[
              { value: 'recent', label: t('patient.progress.recent') },
              { value: 'all', label: t('patient.progress.all') },
            ]}
          />
        </div>
      </header>

      <div className="pt-tiles pt-tiles--wide">
        <div className="pt-tile card">
          <span className="pt-tile__label">{t('patient.progress.sessions')}</span>
          <strong>
            {formatNumber(data.sessions_done, lang)}
            <small>/{formatNumber(data.sessions_planned, lang)}</small>
          </strong>
          {data.sessions_planned ? (
            <span className="pt-tile__sub pt-tile__sub--good">{formatPercent((100 * data.sessions_done) / data.sessions_planned, lang)}</span>
          ) : null}
        </div>
        <div className="pt-tile card">
          <span className="pt-tile__label">{t('patient.progress.best', { exercise: exercise?.name ?? '' })}</span>
          <strong>{angle(last?.best_angle)}</strong>
          {gain !== null ? (
            <span className="pt-tile__sub pt-tile__sub--good">
              {t('patient.progress.gain', { angle: `${gain >= 0 ? '+' : '−'}${angle(Math.abs(gain))}`, week: formatNumber(first!.week_no, lang) })}
            </span>
          ) : null}
        </div>
        <div className="pt-tile card">
          <span className="pt-tile__label">{t('patient.progress.pain')}</span>
          <strong>
            {data.average_pain === null ? '–' : formatNumber(data.average_pain, lang, { maximumFractionDigits: 1 })}
            <small>/{formatNumber(10, lang)}</small>
          </strong>
          {data.average_pain !== null ? (
            <span className="pt-tile__sub">{t(`patient.pain.band.${painBand(Math.round(data.average_pain))}`)}</span>
          ) : null}
        </div>
      </div>

      {exercise ? (
        <section className="pt-chart card" aria-labelledby="angle-title">
          <div className="pt-section-head">
            <div>
              <h2 id="angle-title">{t('patient.progress.angleTitle', { exercise: exercise.name })}</h2>
              <p>{t('patient.progress.angleSub')}</p>
            </div>
            {toTarget !== null ? <span className="pt-chip pt-chip--target">{t('patient.progress.toTarget', { angle: angle(toTarget) })}</span> : null}
          </div>
          {measured.length > 1 ? (
            <SegmentedControl
              legend={t('patient.progress.exercise')}
              name="exercise"
              value={exercise.code}
              onChange={setCode}
              options={measured.map((e) => ({ value: e.code, label: e.name }))}
            />
          ) : null}
          {/* The chart is a picture for sighted users; the table below carries the same numbers for everyone. */}
          <div className="pt-chart__plot" aria-hidden="true">
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={shown} margin={{ top: 12, bottom: 0, right: rtl ? 0 : 16, left: rtl ? 16 : 0 }}>
                <CartesianGrid stroke={colors.grid} vertical={false} />
                <XAxis dataKey="week_no" tickFormatter={weekLabel} reversed={rtl} tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis orientation={rtl ? 'right' : 'left'} domain={['dataMin - 10', 'dataMax + 10']} tickFormatter={(v: number) => angle(v)} tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false} width={48} />
                <Tooltip formatter={(v) => angle(Number(v))} labelFormatter={(n) => weekLabel(Number(n))} />
                {exercise.target_angle !== null ? (
                  <ReferenceLine y={exercise.target_angle} stroke={colors.target} strokeDasharray="6 6" strokeWidth={2} ifOverflow="extendDomain" />
                ) : null}
                <Line type="monotone" dataKey="best_angle" stroke={colors.rom} strokeWidth={3} dot={{ r: 4, fill: colors.rom }} connectNulls isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <table className="sr-only">
            <caption>{t('patient.progress.angleTitle', { exercise: exercise.name })}</caption>
            <tbody>
              {shown.map((w) => (
                <tr key={w.week_no}>
                  <th scope="row">{weekLabel(w.week_no)}</th>
                  <td>{angle(w.best_angle)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}

      <div className="pt-charts-2">
        <section className="pt-chart card" aria-labelledby="acc-title">
          <h2 id="acc-title">{t('patient.progress.accuracy')}</h2>
          <p className="pt-chart__big">{scorePoints.length ? formatPercent(scorePoints.at(-1)!.avg_score!, lang) : '–'}</p>
          <div className="pt-chart__plot" aria-hidden="true">
            <ResponsiveContainer width="100%" height={90}>
              <LineChart data={scorePoints} margin={{ top: 6, right: 8, bottom: 0, left: 8 }}>
                <XAxis dataKey="week_no" hide reversed={rtl} />
                <YAxis hide domain={[0, 100]} />
                <Line type="monotone" dataKey="avg_score" stroke={colors.score} strokeWidth={2.5} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="pt-chart card" aria-labelledby="pain-title">
          <h2 id="pain-title">{t('patient.progress.painAfter')}</h2>
          <p className="pt-chart__big">
            {painPoints.length ? formatNumber(painPoints.at(-1)!.avg_pain!, lang, { maximumFractionDigits: 1 }) : '–'}
          </p>
          <div className="pt-chart__plot" aria-hidden="true">
            <ResponsiveContainer width="100%" height={90}>
              <BarChart data={painPoints} margin={{ top: 6, right: 8, bottom: 0, left: 8 }}>
                <XAxis dataKey="week_no" hide reversed={rtl} />
                <YAxis hide domain={[0, 10]} />
                <Bar dataKey="avg_pain" fill={colors.pain} radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="pt-muted pt-chart__note">{t('patient.progress.painScale')}</p>
        </section>
      </div>

      <section className="pt-recent" aria-labelledby="recent-title">
        <h2 id="recent-title">{t('patient.progress.recentTitle')}</h2>
        <ul className="pt-sessions">
          {(sessions.data?.data ?? []).map((s) => (
            <SessionRow key={s.id} s={s} lang={lang} />
          ))}
        </ul>
      </section>

      <div className="pt-privacy card">
        <PrivacyNote />
        <p className="pt-privacy__note">{t('app.disclaimer')}</p>
      </div>
    </div>
  )
}

function SessionRow({ s, lang }: { s: SessionItem; lang: Lang }) {
  const { t } = useTranslation()
  return (
    <li>
      <Link className="pt-session card" to={localeHref(`/patient/session/${s.id}`, lang)}>
        <span className="pt-session__icon">
          <Icon icon={Dumbbell} size={20} />
        </span>
        <span className="pt-session__main">
          <strong>{s.exercise_name}</strong>
          <span className="pt-muted">
            {t('patient.progress.when', {
              when: formatDate(s.started_at, lang, { weekday: 'short', day: 'numeric', month: 'short' }),
              minutes: formatNumber(s.minutes, lang),
            })}
          </span>
        </span>
        <span className="pt-session__end">
          <span className="pt-chip pt-chip--good">{t('patient.progress.accuracyOf', { score: formatPercent(s.score, lang) })}</span>
          {s.pain !== null ? <span className="pt-muted">{t('patient.painOf10', { pain: formatNumber(s.pain, lang) })}</span> : null}
        </span>
        <Icon icon={ChevronRight} size={18} directional />
      </Link>
    </li>
  )
}

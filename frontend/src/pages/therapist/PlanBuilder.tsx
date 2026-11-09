// T6 Plan builder (design/screens/therapist/06-plan-builder): a plan week by week: exercises from the
// library with sets, reps, target angle, days per week, rest and a progression note. A new plan is saved as a
// draft and published to the patient; an active plan is changed in place. Weeks that already have sessions
// are locked (the backend refuses changes there), so the history always matches what was prescribed.
import { useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, Copy, Lock, Plus, Search, ShieldAlert, Trash2, Video } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useParams } from 'react-router-dom'

import { ApiError } from '../../api/client'
import type { LibraryExercise, Patient, PlanIn, PlanOut, Side } from '../../api/therapist'
import { createPlan, publishPlan, updatePlan, useLibrary, usePatient, usePatientPlans } from '../../api/therapist'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { StatusChip } from '../../components/StatusChip'
import { formatNumber } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from '../patient/common'
import { useAngle } from '../patient/helpers'
import { TherapistPrivacy } from './common'
import './therapist.css'

type Row = {
  key: string
  week_no: number
  exercise_id: string
  exercise_name: string
  camera_view: 'side' | 'front'
  side: Side
  sets: number
  reps: number
  target_angle: number | null
  days_per_week: number
  rest_seconds: number
  progression_rule: string
}

type Draft = { startDate: string; weeks: number; rows: Row[] }

const LIMITS = { sets: [1, 10], reps: [1, 50], target_angle: [0, 180], days_per_week: [1, 7], rest_seconds: [0, 600] } as const
type NumberField = keyof typeof LIMITS

const today = () => new Date().toISOString().slice(0, 10)

function fromPlan(plan: PlanOut | null): Draft {
  if (!plan) return { startDate: today(), weeks: 4, rows: [] }
  return {
    startDate: plan.start_date,
    weeks: plan.weeks,
    rows: [...plan.rows]
      .sort((a, b) => a.week_no - b.week_no || a.sort_order - b.sort_order)
      .map((r) => ({ ...r, key: r.id, progression_rule: r.progression_rule ?? '' })),
  }
}

export default function PlanBuilder() {
  const { id } = useParams()
  const patient = usePatient(id)
  const plans = usePatientPlans(id)
  const library = useLibrary()
  return (
    <div className="tp enter">
      <QueryView query={patient}>
        {(p) => (
          <QueryView query={plans}>
            {(page) => (
              <QueryView query={library}>
                {(lib) => {
                  const plan = page.data.find((x) => x.status === 'active') ?? page.data.find((x) => x.status === 'draft') ?? null
                  // keyed by patient, not plan: saving a new plan must not reset the page (and its message)
                  return <Builder key={p.id} patient={p} plan={plan} library={lib.data.filter((e) => e.is_active)} />
                }}
              </QueryView>
            )}
          </QueryView>
        )}
      </QueryView>
    </div>
  )
}

function Builder({ patient, plan, library }: { patient: Patient; plan: PlanOut | null; library: LibraryExercise[] }) {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const location = useLocation()
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<Draft>(() => fromPlan(plan))
  const [week, setWeek] = useState(() => (plan ? Math.min(plan.current_week, plan.weeks) : 1))
  const [query, setQuery] = useState('')
  const [busy, setBusy] = useState<'save' | 'publish' | null>(null)
  const [message, setMessage] = useState<{ tone: 'success' | 'error'; text: string } | null>(
    (location.state as { added?: boolean } | null)?.added ? { tone: 'success', text: t('therapist.plan.added') } : null,
  )
  usePageTitle(t('therapist.plan.pageTitle', { name: patient.full_name }))

  const locked = useMemo(() => new Set(plan?.locked_weeks ?? []), [plan])
  const status = plan?.status ?? 'new'
  const isLocked = locked.has(week)
  const weekRows = draft.rows.filter((r) => r.week_no === week)
  const lastLocked = Math.max(0, ...locked)

  const change = (fn: (d: Draft) => Draft) => {
    setDraft(fn)
    setMessage(null)
  }

  const add = (ex: LibraryExercise) => {
    const side: Side = patient.affected_side
    change((d) => ({
      ...d,
      rows: [
        ...d.rows,
        {
          key: crypto.randomUUID(), week_no: week, exercise_id: ex.id, exercise_name: ex.name, camera_view: ex.camera_view, side,
          sets: 2, reps: 10, target_angle: ex.default_target_angle, days_per_week: 5, rest_seconds: 60, progression_rule: '',
        },
      ],
    }))
  }

  const update = (key: string, patch: Partial<Row>) => change((d) => ({ ...d, rows: d.rows.map((r) => (r.key === key ? { ...r, ...patch } : r)) }))
  const remove = (key: string) => change((d) => ({ ...d, rows: d.rows.filter((r) => r.key !== key) }))
  const move = (key: string, step: -1 | 1) =>
    change((d) => {
      const inWeek = d.rows.filter((r) => r.week_no === week)
      const i = inWeek.findIndex((r) => r.key === key)
      const j = i + step
      if (j < 0 || j >= inWeek.length) return d
      ;[inWeek[i], inWeek[j]] = [inWeek[j], inWeek[i]]
      return { ...d, rows: [...d.rows.filter((r) => r.week_no !== week), ...inWeek] }
    })

  /** This week's exercises replace those of every later week that is not locked. */
  const copyForward = () =>
    change((d) => {
      const later = Array.from({ length: d.weeks - week }, (_, i) => week + 1 + i).filter((w) => !locked.has(w))
      const kept = d.rows.filter((r) => !later.includes(r.week_no))
      const copies = later.flatMap((w) => weekRows.map((r) => ({ ...r, key: crypto.randomUUID(), week_no: w })))
      return { ...d, rows: [...kept, ...copies] }
    })

  const setWeeks = (n: number) => {
    const weeks = Math.max(Math.max(1, lastLocked), Math.min(52, n || 1))
    if (week > weeks) setWeek(weeks)
    change((d) => ({ ...d, weeks, rows: d.rows.filter((r) => r.week_no <= weeks) }))
  }

  const problems = useMemo(() => {
    const found: string[] = []
    const seen = new Set<string>()
    for (const r of draft.rows) {
      for (const f of Object.keys(LIMITS) as NumberField[]) {
        const v = r[f]
        if (f === 'target_angle' && v === null) continue
        const [lo, hi] = LIMITS[f]
        if (v === null || !Number.isInteger(v) || v < lo || v > hi) {
          found.push(t('therapist.plan.badValue', { week: formatNumber(r.week_no, lang), exercise: r.exercise_name, field: t(`therapist.plan.field_${f}`), lo, hi }))
        }
      }
      const k = `${r.week_no}|${r.exercise_id}|${r.side}`
      if (seen.has(k)) found.push(t('therapist.plan.twice', { week: formatNumber(r.week_no, lang), exercise: r.exercise_name }))
      seen.add(k)
    }
    return found
  }, [draft.rows, t, lang])

  const body = (): PlanIn => {
    const order = new Map<number, number>()
    return {
      start_date: draft.startDate,
      weeks: draft.weeks,
      rows: draft.rows.map((r) => {
        const n = (order.get(r.week_no) ?? 0) + 1
        order.set(r.week_no, n)
        return {
          week_no: r.week_no, exercise_id: r.exercise_id, side: r.side, sets: r.sets, reps: r.reps, target_angle: r.target_angle,
          days_per_week: r.days_per_week, rest_seconds: r.rest_seconds, progression_rule: r.progression_rule.trim() || null, sort_order: n,
        }
      }),
    }
  }

  const save = async (publish: boolean) => {
    if (problems.length) return setMessage({ tone: 'error', text: problems[0] })
    if (publish && !draft.rows.length) return setMessage({ tone: 'error', text: t('therapist.plan.empty') })
    setBusy(publish ? 'publish' : 'save')
    try {
      let saved = plan ? await updatePlan(plan.id, body(), lang) : await createPlan(patient.id, body(), lang)
      if (publish && saved.status === 'draft') saved = await publishPlan(saved.id, lang)
      await queryClient.invalidateQueries({ queryKey: ['t'] })
      setMessage({ tone: 'success', text: publish ? t('therapist.plan.published') : t('therapist.plan.saved') })
      return saved
    } catch (e) {
      const code = e instanceof ApiError ? e.code : ''
      setMessage({ tone: 'error', text: i18n.exists(`therapist.plan.error_${code}`) ? t(`therapist.plan.error_${code}`) : t('errors.generic') })
    } finally {
      setBusy(null)
    }
  }

  const visibleLibrary = library.filter((e) => e.name.toLowerCase().includes(query.trim().toLowerCase()))
  const totals = { exercises: weekRows.length, sets: weekRows.reduce((s, r) => s + r.sets, 0), reps: weekRows.reduce((s, r) => s + r.sets * r.reps, 0) }

  return (
    <>
      <nav className="tp-crumbs" aria-label={t('therapist.profile.crumbs')}>
        <Link to={localeHref('/therapist/patients', lang)}>{t('pages.patients')}</Link>
        <span aria-hidden="true">/</span>
        <Link to={localeHref(`/therapist/patients/${patient.id}`, lang)}>
          <bdi>{patient.full_name}</bdi>
        </Link>
      </nav>

      <header className="tp-head">
        <div className="tp-head__text">
          <h1>{t('therapist.plan.title', { name: patient.full_name })}</h1>
          <p>{patient.condition}</p>
        </div>
        <div className="tp-plan-meta">
          <label className="tp-meta-field">
            <span>{t('therapist.plan.start')}</span>
            <input type="date" dir="ltr" value={draft.startDate} disabled={locked.size > 0}
              onChange={(e) => change((d) => ({ ...d, startDate: e.target.value || d.startDate }))} />
          </label>
          <label className="tp-meta-field">
            <span>{t('therapist.plan.length')}</span>
            <input type="number" min={Math.max(1, lastLocked)} max={52} value={draft.weeks} onChange={(e) => setWeeks(Number(e.target.value))} />
          </label>
          <StatusChip tone={status === 'active' ? 'good' : 'neutral'} label={t(`therapist.plan.status_${status}`)} />
        </div>
      </header>

      <nav className="tp-weeks" aria-label={t('therapist.plan.weeks')}>
        {Array.from({ length: draft.weeks }, (_, i) => i + 1).map((w) => (
          <button key={w} type="button" className="tp-week" aria-current={w === week ? 'page' : undefined} onClick={() => setWeek(w)}>
            {t('patient.progress.weekShort', { n: formatNumber(w, lang) })}
            {locked.has(w) ? <Icon icon={Lock} size={14} /> : null}
            {draft.rows.some((r) => r.week_no === w) ? null : <span className="sr-only">{t('therapist.plan.emptyWeek')}</span>}
          </button>
        ))}
      </nav>

      <div className="tp-builder">
        <aside className="tp-card card tp-library" aria-labelledby="library-title">
          <h2 id="library-title">{t('therapist.plan.library')}</h2>
          <div className="tp-search tp-search--small">
            <Icon icon={Search} className="tp-search__icon" />
            <label className="sr-only" htmlFor="library-search">
              {t('therapist.plan.filter')}
            </label>
            <input id="library-search" type="search" value={query} placeholder={t('therapist.plan.filter')} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <ul className="tp-library__list">
            {visibleLibrary.map((ex) => {
              const already = weekRows.some((r) => r.exercise_id === ex.id && r.side === patient.affected_side)
              return (
                <li key={ex.id} className="tp-library__item">
                  <div>
                    <p className="tp-strong">{ex.name}</p>
                    <p className="tp-muted">
                      {t(`patient.camera.${ex.camera_view}`)}
                      {ex.default_target_angle !== null ? ` · ${t('patient.today.target', { angle: angle(ex.default_target_angle) })}` : ''}
                    </p>
                  </div>
                  <Button variant="secondary" className="tp-btn-sm" disabled={isLocked || already} onClick={() => add(ex)}>
                    <Icon icon={Plus} size={16} />
                    {t('therapist.plan.add')}
                    <span className="sr-only">{ex.name}</span>
                  </Button>
                </li>
              )
            })}
          </ul>
        </aside>

        <section className="tp-week-rows" aria-labelledby="week-title">
          <div className="tp-card__head">
            <h2 id="week-title">{t('therapist.plan.weekTitle', { week: formatNumber(week, lang) })}</h2>
            {weekRows.length && week < draft.weeks && !isLocked ? (
              <Button variant="secondary" className="tp-btn-sm" onClick={copyForward}>
                <Icon icon={Copy} size={16} />
                {t('therapist.plan.copyForward')}
              </Button>
            ) : null}
          </div>
          {isLocked ? <Notice icon={Lock}>{t('therapist.plan.lockedWeek')}</Notice> : null}
          {weekRows.length === 0 ? <p className="tp-empty card">{t('therapist.plan.emptyWeekHint')}</p> : null}
          <ol className="tp-rx-list">
            {weekRows.map((r, i) => (
              <li key={r.key} className="tp-rx card">
                <div className="tp-rx__head">
                  <div>
                    <h3>
                      {formatNumber(i + 1, lang)}. {r.exercise_name}
                    </h3>
                    <p className="tp-muted">
                      <Icon icon={Video} size={14} /> {t(`patient.camera.${r.camera_view}`)}
                    </p>
                  </div>
                  {isLocked ? null : (
                    <div className="tp-rx__tools">
                      <button type="button" className="tp-icon-btn" disabled={i === 0} onClick={() => move(r.key, -1)}>
                        <Icon icon={ArrowUp} size={18} />
                        <span className="sr-only">{t('therapist.plan.up', { exercise: r.exercise_name })}</span>
                      </button>
                      <button type="button" className="tp-icon-btn" disabled={i === weekRows.length - 1} onClick={() => move(r.key, 1)}>
                        <Icon icon={ArrowDown} size={18} />
                        <span className="sr-only">{t('therapist.plan.down', { exercise: r.exercise_name })}</span>
                      </button>
                      <button type="button" className="tp-icon-btn tp-icon-btn--danger" onClick={() => remove(r.key)}>
                        <Icon icon={Trash2} size={18} />
                        <span className="sr-only">{t('therapist.plan.remove', { exercise: r.exercise_name })}</span>
                      </button>
                    </div>
                  )}
                </div>
                <fieldset className="tp-rx__fields" disabled={isLocked}>
                  <legend className="sr-only">{r.exercise_name}</legend>
                  <label className="tp-rx__field">
                    <span>{t('therapist.plan.field_side')}</span>
                    <select value={r.side} onChange={(e) => update(r.key, { side: e.target.value as Side })}>
                      {(['left', 'right', 'both'] as const).map((s) => (
                        <option key={s} value={s}>
                          {t(`patient.side.${s}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                  {(Object.keys(LIMITS) as NumberField[]).map((f) => (
                    <label key={f} className={`tp-rx__field${f === 'target_angle' ? ' tp-rx__field--target' : ''}`}>
                      <span>{t(`therapist.plan.field_${f}`)}</span>
                      <input
                        type="number"
                        inputMode="numeric"
                        min={LIMITS[f][0]}
                        max={LIMITS[f][1]}
                        value={r[f] ?? ''}
                        placeholder={f === 'target_angle' ? '–' : undefined}
                        onChange={(e) => update(r.key, { [f]: e.target.value === '' ? (f === 'target_angle' ? null : 0) : Number(e.target.value) })}
                      />
                    </label>
                  ))}
                  <label className="tp-rx__field tp-rx__field--wide">
                    <span>{t('therapist.plan.field_progression')}</span>
                    <input type="text" maxLength={300} value={r.progression_rule} placeholder={t('therapist.plan.progressionHint')}
                      onChange={(e) => update(r.key, { progression_rule: e.target.value })} />
                  </label>
                </fieldset>
              </li>
            ))}
          </ol>
        </section>

        <aside className="tp-summary">
          <section className="tp-card card" aria-labelledby="summary-title">
            <h2 id="summary-title">{t('therapist.plan.summary')}</h2>
            <dl className="tp-totals">
              <div>
                <dt>{t('therapist.plan.exercises')}</dt>
                <dd>{formatNumber(totals.exercises, lang)}</dd>
              </div>
              <div>
                <dt>{t('therapist.plan.sets')}</dt>
                <dd>{formatNumber(totals.sets, lang)}</dd>
              </div>
              <div>
                <dt>{t('therapist.plan.repsPerDay')}</dt>
                <dd>{formatNumber(totals.reps, lang)}</dd>
              </div>
            </dl>
          </section>
          <div className="tp-advice">
            <p className="pt-kicker-title">
              <Icon icon={ShieldAlert} size={18} />
              {t('therapist.plan.adviceTitle')}
            </p>
            <p>{t('therapist.plan.adviceBody')}</p>
          </div>
          <section className="tp-card card tp-actions">
            {message ? (
              <Notice tone={message.tone} live>
                {message.text}
              </Notice>
            ) : null}
            {status === 'active' ? (
              <Button size="lg" block loading={busy === 'save'} onClick={() => void save(false)}>
                {t('therapist.plan.saveChanges')}
              </Button>
            ) : (
              <>
                <Button size="lg" block loading={busy === 'publish'} disabled={busy !== null} onClick={() => void save(true)}>
                  {t('therapist.plan.publish')}
                </Button>
                <Button variant="secondary" block loading={busy === 'save'} disabled={busy !== null} onClick={() => void save(false)}>
                  {t('therapist.plan.saveDraft')}
                </Button>
              </>
            )}
            <p className="tp-muted">{status === 'active' ? t('therapist.plan.activeNote') : t('therapist.plan.draftNote')}</p>
          </section>
        </aside>
      </div>
      <TherapistPrivacy />
    </>
  )
}

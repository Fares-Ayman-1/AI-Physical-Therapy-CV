// T2 Patients (design/screens/therapist/02-patients): every patient with week, adherence, last session,
// accuracy, pain and status; filter by status, sort, search (from the top bar), and add a patient (T3).
import { ChevronRight, Mail, Plus, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import type { PatientItem, PatientStatus } from '../../api/therapist'
import { usePatients } from '../../api/therapist'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { formatNumber, formatPercent } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from '../patient/common'
import { painBand } from '../patient/helpers'
import { AddPatient } from './AddPatient'
import { Avatar, PageHead, PatientStatusChip, TherapistPrivacy } from './common'
import { whenText } from './time'
import './therapist.css'

type Filter = 'all' | PatientStatus
type Sort = 'attention' | 'name' | 'adherence' | 'recent'
const PAGE = 12
const RANK: Record<PatientStatus, number> = { alert: 0, needs_attention: 1, no_plan: 2, on_track: 3 }

export function Patients() {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const search = params.get('search') ?? ''
  const adding = params.get('add') === '1'
  const patients = usePatients(search)
  usePageTitle(t('pages.patients'))

  const setAdding = (on: boolean) => {
    const next = new URLSearchParams(params)
    if (on) next.set('add', '1')
    else next.delete('add')
    setParams(next, { replace: true })
  }

  return (
    <div className="tp enter">
      <PageHead
        title={t('pages.patients')}
        count={patients.data ? t('therapist.patients.count', { count: patients.data.pagination.total }) : undefined}
        intro={t('therapist.patients.intro')}
        actions={
          <Button onClick={() => setAdding(true)}>
            <Icon icon={Plus} size={18} />
            {t('therapist.patients.add')}
          </Button>
        }
      />
      <form
        className="tp-search"
        role="search"
        onSubmit={(e) => {
          e.preventDefault()
          const q = new FormData(e.currentTarget).get('q')?.toString().trim() ?? ''
          navigate(localeHref(`/therapist/patients${q ? `?search=${encodeURIComponent(q)}` : ''}`, lang))
        }}
      >
        <Icon icon={Search} className="tp-search__icon" />
        <label className="sr-only" htmlFor="patients-search">
          {t('search.patients')}
        </label>
        <input id="patients-search" name="q" type="search" defaultValue={search} key={search} placeholder={t('search.placeholder')} />
      </form>
      <QueryView query={patients}>{(data) => <PatientTable rows={data.data} search={search} />}</QueryView>
      <TherapistPrivacy />
      <AddPatient open={adding} onClose={() => setAdding(false)} />
    </div>
  )
}

function PatientTable({ rows, search }: { rows: PatientItem[]; search: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [filter, setFilter] = useState<Filter>('all')
  const [sort, setSort] = useState<Sort>('attention')
  const [page, setPage] = useState(0)
  const [now] = useState(() => new Date())

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: rows.length }
    for (const r of rows) c[r.status] = (c[r.status] ?? 0) + 1
    return c
  }, [rows])

  const shown = useMemo(() => {
    const list = rows.filter((r) => filter === 'all' || r.status === filter)
    const by: Record<Sort, (a: PatientItem, b: PatientItem) => number> = {
      attention: (a, b) => RANK[a.status] - RANK[b.status] || (a.adherence ?? 101) - (b.adherence ?? 101),
      name: (a, b) => a.full_name.localeCompare(b.full_name, lang),
      adherence: (a, b) => (a.adherence ?? 101) - (b.adherence ?? 101),
      recent: (a, b) => (b.last_session_at ?? '').localeCompare(a.last_session_at ?? ''),
    }
    return [...list].sort(by[sort])
  }, [rows, filter, sort, lang])

  const pages = Math.max(1, Math.ceil(shown.length / PAGE))
  const current = Math.min(page, pages - 1)
  const visible = shown.slice(current * PAGE, current * PAGE + PAGE)
  const filters: Filter[] = ['all', 'alert', 'needs_attention', 'on_track', 'no_plan']

  if (rows.length === 0) {
    return <p className="tp-empty card">{search ? t('therapist.patients.noMatch', { search }) : t('therapist.patients.none')}</p>
  }

  return (
    <section className="tp-card card" aria-label={t('pages.patients')}>
      <div className="tp-toolbar">
        <div className="tp-filters" role="group" aria-label={t('therapist.patients.filter')}>
          {filters.map((f) => (
            <button key={f} type="button" className="tp-filter" aria-pressed={filter === f} onClick={() => { setFilter(f); setPage(0) }}>
              {f === 'all' ? t('therapist.patients.all') : t(`therapist.status.${f}`)}
              <span className="tp-filter__n">{formatNumber(counts[f] ?? 0, lang)}</span>
            </button>
          ))}
        </div>
        <label className="tp-sort">
          <span>{t('therapist.patients.sort')}</span>
          <select value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            {(['attention', 'adherence', 'recent', 'name'] as const).map((s) => (
              <option key={s} value={s}>
                {t(`therapist.patients.sort_${s}`)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <table className="tp-table">
        <thead>
          <tr>
            <th scope="col">{t('therapist.table.patient')}</th>
            <th scope="col">{t('therapist.table.week')}</th>
            <th scope="col">{t('therapist.table.adherence')}</th>
            <th scope="col">{t('therapist.table.lastSession')}</th>
            <th scope="col">{t('therapist.table.accuracy')}</th>
            <th scope="col">{t('therapist.table.avgPain')}</th>
            <th scope="col">{t('therapist.table.status')}</th>
            <th scope="col">
              <span className="sr-only">{t('therapist.table.action')}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {visible.map((p) => {
            const href = localeHref(`/therapist/patients/${p.id}`, lang)
            return (
              <tr key={p.id}>
                <td data-label={t('therapist.table.patient')}>
                  <Link className="tp-person" to={href}>
                    <Avatar name={p.full_name} tone={p.status} />
                    <span>
                      <bdi className="tp-strong">{p.full_name}</bdi>
                      <span className="tp-muted">{p.condition}</span>
                      {p.invitation_pending ? (
                        <span className="tp-pending">
                          <Icon icon={Mail} size={14} />
                          {t('therapist.patients.invited')}
                        </span>
                      ) : null}
                    </span>
                  </Link>
                </td>
                <td data-label={t('therapist.table.week')}>
                  {p.plan ? t('therapist.patients.week', { week: formatNumber(p.plan.week, lang), weeks: formatNumber(p.plan.weeks, lang) }) : '–'}
                </td>
                <td data-label={t('therapist.table.adherence')}>
                  {p.adherence === null ? '–' : (
                    <div className="tp-adherence">
                      <span className="tp-num">{formatPercent(p.adherence, lang)}</span>
                      <span className="tp-track" aria-hidden="true">
                        <span
                          className={`tp-fill${p.adherence < 60 ? ' tp-fill--error' : p.adherence < 80 ? ' tp-fill--warn' : ' tp-fill--good'}`}
                          style={{ transform: `scaleX(${Math.min(1, p.adherence / 100)})` }}
                        />
                      </span>
                    </div>
                  )}
                </td>
                <td data-label={t('therapist.table.lastSession')}>{p.last_session_at ? whenText(p.last_session_at, lang, t, now) : t('therapist.patients.noSession')}</td>
                <td data-label={t('therapist.table.accuracy')} className="tp-num">
                  {p.recent_accuracy === null ? '–' : formatPercent(p.recent_accuracy, lang)}
                </td>
                <td data-label={t('therapist.table.avgPain')}>
                  {p.recent_pain === null ? '–' : (
                    <span className={`tp-pain tp-pain--${painBand(Math.round(p.recent_pain))}`}>
                      {formatNumber(p.recent_pain, lang, { maximumFractionDigits: 1 })}
                    </span>
                  )}
                </td>
                <td data-label={t('therapist.table.status')}>
                  <PatientStatusChip status={p.status} />
                </td>
                <td>
                  <Link className="tp-row-link" to={href}>
                    <Icon icon={ChevronRight} size={18} directional />
                    <span className="sr-only">{t('therapist.patients.open', { name: p.full_name })}</span>
                  </Link>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {shown.length === 0 ? <p className="tp-empty">{t('therapist.patients.noneInFilter')}</p> : null}

      {pages > 1 ? (
        <nav className="tp-pager" aria-label={t('therapist.patients.pages')}>
          <span className="tp-muted">
            {t('therapist.patients.showing', {
              from: formatNumber(current * PAGE + 1, lang),
              to: formatNumber(Math.min(shown.length, current * PAGE + PAGE), lang),
              total: formatNumber(shown.length, lang),
            })}
          </span>
          <Button variant="secondary" disabled={current === 0} onClick={() => setPage(current - 1)}>
            {t('therapist.patients.previous')}
          </Button>
          <Button variant="secondary" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>
            {t('therapist.patients.next')}
          </Button>
        </nav>
      ) : null}
    </section>
  )
}

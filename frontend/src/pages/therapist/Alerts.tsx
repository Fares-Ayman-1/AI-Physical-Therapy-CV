// T7 Alerts (design/screens/therapist/07-alerts): open and resolved alerts, most severe first, filtered by
// rule; mark one resolved with a note; the rules that raise them, with their example thresholds.
import { ArrowRight, CircleCheck, Info, Settings2 } from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import type { Alert, AlertRule } from '../../api/therapist'
import { useAlertRules, useAlerts, useResolveAlert } from '../../api/therapist'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { formatDate, formatNumber } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { QueryView } from '../patient/common'
import { Avatar, PageHead, RuleIcon, TherapistPrivacy } from './common'
import { whenText } from './time'
import './therapist.css'

type Tab = 'open' | 'resolved'

export function Alerts() {
  const { t } = useTranslation()
  const lang = useLang()
  const [tab, setTab] = useState<Tab>('open')
  const [rule, setRule] = useState('all')
  const open = useAlerts('open')
  const resolved = useAlerts('resolved')
  const rules = useAlertRules()
  usePageTitle(t('pages.alerts'))
  const list = tab === 'open' ? open : resolved

  return (
    <div className="tp enter">
      <PageHead title={t('pages.alerts')} intro={t('therapist.alerts.intro')} />
      <nav className="tp-tabs" aria-label={t('therapist.alerts.tabs')}>
        {(['open', 'resolved'] as const).map((k) => {
          const q = k === 'open' ? open : resolved
          return (
            <button key={k} type="button" className="tp-tab" aria-current={tab === k ? 'page' : undefined} onClick={() => setTab(k)}>
              {t(`therapist.alerts.tab_${k}`)}
              {q.data ? <span className="tp-filter__n">{formatNumber(q.data.pagination.total, lang)}</span> : null}
            </button>
          )
        })}
      </nav>

      <div className="tp-grid tp-grid--wide-start">
        <div className="tp-stack">
          <QueryView query={list}>
            {(page) => {
              const count = (code: string) => page.data.filter((a) => a.rule_code === code).length
              // rules that are off and have nothing here would only add a 0 to the row
              const codes = (rules.data?.data ?? []).filter((r) => r.is_active || count(r.code) > 0).map((r) => r.code)
              const shown = rule === 'all' ? page.data : page.data.filter((a) => a.rule_code === rule)
              return (
                <>
                  <div className="tp-filters" role="group" aria-label={t('therapist.alerts.filter')}>
                    <button type="button" className="tp-filter" aria-pressed={rule === 'all'} onClick={() => setRule('all')}>
                      {t('therapist.patients.all')}
                      <span className="tp-filter__n">{formatNumber(page.data.length, lang)}</span>
                    </button>
                    {codes.map((code) => (
                      <button key={code} type="button" className="tp-filter" aria-pressed={rule === code} onClick={() => setRule(code)}>
                        {rules.data?.data.find((r) => r.code === code)?.name}
                        <span className="tp-filter__n">{formatNumber(count(code), lang)}</span>
                      </button>
                    ))}
                  </div>
                  {shown.length === 0 ? (
                    <div className="tp-empty card">
                      <Icon icon={CircleCheck} size={24} />
                      <p>{tab === 'open' ? t('therapist.alerts.noneOpen') : t('therapist.alerts.noneResolved')}</p>
                    </div>
                  ) : (
                    <ul className="tp-alerts">
                      {shown.map((a) => (
                        <AlertCard key={a.id} alert={a} />
                      ))}
                    </ul>
                  )}
                </>
              )
            }}
          </QueryView>
        </div>
        <QueryView query={rules}>{(page) => <RulesPanel rules={page.data} />}</QueryView>
      </div>
      <TherapistPrivacy />
    </div>
  )
}

function AlertCard({ alert }: { alert: Alert }) {
  const { t } = useTranslation()
  const lang = useLang()
  const resolve = useResolveAlert()
  const [now] = useState(() => new Date())
  const [resolving, setResolving] = useState(false)
  const [note, setNote] = useState('')

  const submit = (e: FormEvent) => {
    e.preventDefault()
    resolve.mutate({ id: alert.id, note: note.trim() || null })
  }

  return (
    <li className={`tp-alert card tp-alert--${alert.resolved_at ? 'resolved' : alert.severity}`}>
      <div className="tp-alert__head">
        <Avatar name={alert.patient_name} />
        <div className="tp-alert__who">
          <p>
            <bdi className="tp-strong">{alert.patient_name}</bdi>
            <span className={`tp-rule tp-rule--${alert.severity}`}>{alert.rule_name}</span>
          </p>
          <p className="tp-muted">{t('therapist.alerts.raised', { when: whenText(alert.created_at, lang, t, now) })}</p>
        </div>
        {alert.severity === 'high' && !alert.resolved_at ? <span className="tp-urgent">{t('therapist.alerts.urgent')}</span> : null}
      </div>
      <div className="tp-alert__message">
        <RuleIcon code={alert.rule_code} severity={alert.severity} />
        <p>{alert.message}</p>
      </div>
      {alert.resolved_at ? (
        <p className="tp-alert__resolved">
          <Icon icon={CircleCheck} size={16} />
          <span>
            {t('therapist.alerts.resolvedBy', {
              name: alert.resolved_by_name ?? '',
              when: formatDate(alert.resolved_at, lang, { day: 'numeric', month: 'short' }),
            })}
            {alert.resolution_note ? ` · ${alert.resolution_note}` : ''}
          </span>
        </p>
      ) : resolving ? (
        <form className="tp-note-form" onSubmit={submit}>
          <label className="field__label" htmlFor={`note-${alert.id}`}>
            {t('therapist.alerts.note')}
          </label>
          <textarea id={`note-${alert.id}`} className="field__input" rows={2} maxLength={1000} value={note}
            placeholder={t('therapist.alerts.notePlaceholder')} onChange={(e) => setNote(e.target.value)} />
          <div className="tp-alert__actions">
            <Button type="submit" loading={resolve.isPending}>
              {t('therapist.alerts.confirm')}
            </Button>
            <Button variant="secondary" onClick={() => setResolving(false)}>
              {t('therapist.add.cancel')}
            </Button>
          </div>
          {resolve.isError ? <Notice tone="error" live>{t('errors.generic')}</Notice> : null}
        </form>
      ) : (
        <div className="tp-alert__actions">
          {alert.session_id ? (
            <Link className="tp-link" to={localeHref(`/therapist/sessions/${alert.session_id}`, lang)}>
              {t('therapist.alerts.viewSession')}
            </Link>
          ) : null}
          <Button variant="secondary" onClick={() => setResolving(true)}>
            <Icon icon={CircleCheck} size={16} />
            {t('therapist.alerts.resolve')}
          </Button>
          <Button to={localeHref(`/therapist/patients/${alert.patient_id}`, lang)}>
            {t('therapist.alerts.openPatient')}
            <Icon icon={ArrowRight} size={16} directional />
          </Button>
        </div>
      )}
    </li>
  )
}

/** The rules that raise alerts, with their example thresholds (read-only in this version). */
function RulesPanel({ rules }: { rules: AlertRule[] }) {
  const { t } = useTranslation()
  return (
    <aside className="tp-card card tp-rules" aria-labelledby="rules-title">
      <h2 id="rules-title" className="pt-kicker-title">
        <Icon icon={Settings2} size={18} />
        {t('therapist.alerts.rules')}
      </h2>
      <Notice icon={Info} title={t('therapist.alerts.exampleTitle')}>
        {t('therapist.alerts.exampleBody')}
      </Notice>
      <ul className="tp-rule-list">
        {rules.map((r) => (
          <li key={r.id} className={r.is_active ? '' : 'is-off'}>
            <p className="tp-rule-list__name">
              <span className={`tp-dot tp-dot--${r.severity}`} aria-hidden="true" />
              <span className="tp-strong">{r.name}</span>
              <span className="tp-muted">{r.is_active ? t('therapist.alerts.active') : t('therapist.alerts.off')}</span>
            </p>
            <p className="tp-muted">{r.description}</p>
          </li>
        ))}
      </ul>
    </aside>
  )
}

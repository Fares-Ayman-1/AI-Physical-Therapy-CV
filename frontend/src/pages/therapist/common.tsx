// Pieces the physiotherapist pages share: page heading, metric tile, patient status chip, alert-rule icon.
import type { LucideIcon } from 'lucide-react'
import { Activity, CalendarX, Flame, ShieldCheck, TrendingDown, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import type { PatientStatus } from '../../api/therapist'
import { Icon } from '../../components/Icon'
import { StatusChip } from '../../components/StatusChip'
import type { Tone } from '../../components/StatusChip'
import { initials } from '../../layouts/initials'

export function PageHead({ title, count, intro, actions }: { title: string; count?: string; intro?: string; actions?: ReactNode }) {
  return (
    <header className="tp-head">
      <div className="tp-head__text">
        <div className="tp-head__title">
          <h1>{title}</h1>
          {count ? <span className="tp-count">{count}</span> : null}
        </div>
        {intro ? <p>{intro}</p> : null}
      </div>
      {actions ? <div className="tp-head__actions">{actions}</div> : null}
    </header>
  )
}

export function Metric({ label, value, sub, icon, tone }: {
  label: string
  value: ReactNode
  sub?: ReactNode
  icon?: LucideIcon
  tone?: 'good' | 'warn' | 'error'
}) {
  return (
    <div className={`tp-metric card${tone ? ` tp-metric--${tone}` : ''}`}>
      <div className="tp-metric__top">
        <span className="tp-metric__label">{label}</span>
        {icon ? <Icon icon={icon} size={20} /> : null}
      </div>
      <strong className="tp-metric__value">{value}</strong>
      {sub ? <span className="tp-metric__sub">{sub}</span> : null}
    </div>
  )
}

const STATUS_TONE: Record<PatientStatus, Tone> = { on_track: 'good', needs_attention: 'warn', alert: 'error', no_plan: 'neutral' }

export function PatientStatusChip({ status }: { status: PatientStatus }) {
  const { t } = useTranslation()
  return <StatusChip tone={STATUS_TONE[status]} label={t(`therapist.status.${status}`)} />
}

const RULE_ICON: Record<string, LucideIcon> = {
  high_pain: Flame,
  missed_sessions: CalendarX,
  performance_drop: TrendingDown,
  getting_worse: Activity,
}

export function RuleIcon({ code, severity }: { code: string; severity: 'high' | 'medium' }) {
  return (
    <span className={`tp-rule-icon tp-rule-icon--${severity}`}>
      <Icon icon={RULE_ICON[code] ?? TriangleAlert} size={18} />
    </span>
  )
}

export function Avatar({ name, tone }: { name: string; tone?: PatientStatus }) {
  return (
    <span className={`tp-avatar${tone ? ` tp-avatar--${tone}` : ''}`} aria-hidden="true">
      {initials(name)}
    </span>
  )
}

/** "Video never leaves the patient's device…" and "does not diagnose", at the foot of each page. */
export function TherapistPrivacy() {
  const { t } = useTranslation()
  return (
    <div className="tp-privacy card">
      <p className="privacy">
        <Icon icon={ShieldCheck} size={16} />
        <span>{t('therapist.privacy')}</span>
      </p>
      <p className="tp-muted">{t('app.disclaimer')}</p>
    </div>
  )
}

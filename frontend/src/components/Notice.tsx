import type { LucideIcon } from 'lucide-react'
import { CircleAlert, CircleCheck, Info, Lock } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { Icon } from './Icon'

type Tone = 'info' | 'success' | 'error'

const ICONS: Record<Tone, LucideIcon> = { info: Info, success: CircleCheck, error: CircleAlert }

type Props = {
  tone?: Tone
  title?: string
  children: ReactNode
  icon?: LucideIcon
  /** Announce it to screen readers when it appears after an action (errors interrupt, the rest waits). */
  live?: boolean
}

export function Notice({ tone = 'info', title, children, icon, live = false }: Props) {
  const role = live ? (tone === 'error' ? 'alert' : 'status') : undefined
  return (
    <div className={`notice notice--${tone}`} role={role}>
      <Icon icon={icon ?? ICONS[tone]} className="notice__icon" />
      <div>
        {title ? <p className="notice__title">{title}</p> : null}
        <p className="notice__body">{children}</p>
      </div>
    </div>
  )
}

/** "Your video never leaves your device…": shown wherever the camera or the numbers are mentioned. */
export function PrivacyNote({ short = false }: { short?: boolean }) {
  const { t } = useTranslation()
  return (
    <p className="privacy">
      <Icon icon={Lock} size={16} />
      <span>{short ? t('privacy.short') : t('privacy.long')}</span>
    </p>
  )
}

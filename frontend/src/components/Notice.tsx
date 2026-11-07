import type { LucideIcon } from 'lucide-react'
import { CircleAlert, Info, Lock } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { Icon } from './Icon'

type Props = {
  tone?: 'info' | 'error'
  title?: string
  children: ReactNode
  icon?: LucideIcon
  /** role="alert" for errors that appear after an action. */
  live?: boolean
}

export function Notice({ tone = 'info', title, children, icon, live = false }: Props) {
  return (
    <div className={`notice notice--${tone}`} role={live ? 'alert' : undefined}>
      <Icon icon={icon ?? (tone === 'error' ? CircleAlert : Info)} className="notice__icon" />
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

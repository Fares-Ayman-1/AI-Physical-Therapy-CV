// Status is never colour alone: every chip has an icon and a word.
import type { LucideIcon } from 'lucide-react'
import { CircleAlert, CircleCheck, CircleDashed, Info, TriangleAlert } from 'lucide-react'

import { Icon } from './Icon'

export type Tone = 'good' | 'warn' | 'error' | 'info' | 'neutral'

const ICONS: Record<Tone, LucideIcon> = {
  good: CircleCheck,
  warn: TriangleAlert,
  error: CircleAlert,
  info: Info,
  neutral: CircleDashed,
}

export function StatusChip({ tone, label, icon }: { tone: Tone; label: string; icon?: LucideIcon }) {
  return (
    <span className={`chip chip--${tone}`}>
      <Icon icon={icon ?? ICONS[tone]} size={14} />
      {label}
    </span>
  )
}

// Icons come from lucide-react (ISC licence). Icons that point a way (arrows, chevrons, sign out) are
// mirrored on Arabic pages; symbols that do not point (search, lock, bell, check) never are.
import type { LucideIcon } from 'lucide-react'

type Props = {
  icon: LucideIcon
  size?: number
  /** Mirror on right-to-left pages. Only for icons that show a direction. */
  directional?: boolean
  className?: string
}

export function Icon({ icon: Glyph, size = 20, directional = false, className = '' }: Props) {
  const classes = ['icon', directional ? 'icon--flip' : '', className].filter(Boolean).join(' ')
  return <Glyph className={classes} size={size} strokeWidth={2} aria-hidden="true" focusable="false" />
}

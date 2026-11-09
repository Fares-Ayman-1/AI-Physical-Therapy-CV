import { LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { Icon } from './Icon'

type Variant = 'primary' | 'secondary' | 'text' | 'danger'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant
  size?: 'md' | 'lg'
  block?: boolean
  /** Shows a spinner and blocks clicks while a request runs. */
  loading?: boolean
  /** Render as a link to this path (already including the language prefix). */
  to?: string
  /** History state for the linked page (with `to`). */
  state?: unknown
  children: ReactNode
}

export function Button({ variant = 'primary', size = 'md', block = false, loading = false, to, state, className = '', children, ...rest }: Props) {
  const classes = ['btn', `btn--${variant}`, size === 'lg' ? 'btn--lg' : '', block ? 'btn--block' : '', className]
    .filter(Boolean)
    .join(' ')
  if (to) {
    return (
      <Link to={to} state={state} className={classes}>
        {children}
      </Link>
    )
  }
  return (
    <button type="button" className={classes} {...rest} disabled={rest.disabled || loading} aria-busy={loading || undefined}>
      {loading ? <Icon icon={LoaderCircle} className="spin" /> : null}
      {children}
    </button>
  )
}

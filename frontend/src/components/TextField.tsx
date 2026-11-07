import type { LucideIcon } from 'lucide-react'
import { CircleAlert, Eye, EyeOff } from 'lucide-react'
import type { InputHTMLAttributes, ReactNode, Ref } from 'react'
import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Icon } from './Icon'

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'size'> & {
  label: string
  /** Shown at the end of the label row, e.g. a "Forgot password?" link. */
  labelAction?: ReactNode
  icon?: LucideIcon
  hint?: string
  error?: string
  /** A button inside the field, at its end (e.g. show password). */
  action?: ReactNode
  ref?: Ref<HTMLInputElement>
}

export function TextField({ label, labelAction, icon, hint, error, action, id, className = '', ref, ...input }: Props) {
  const autoId = useId()
  const inputId = id ?? autoId
  const hintId = hint ? `${inputId}-hint` : undefined
  const errorId = error ? `${inputId}-error` : undefined
  const control = ['field__control', icon ? 'field__control--icon' : '', action ? 'field__control--action' : '']
    .filter(Boolean)
    .join(' ')

  return (
    <div className={`field ${className}`}>
      <div className="field__label-row">
        <label className="field__label" htmlFor={inputId}>
          {label}
        </label>
        {labelAction}
      </div>
      <div className={control}>
        {icon ? <Icon icon={icon} className="field__icon" /> : null}
        <input
          ref={ref}
          id={inputId}
          className="field__input"
          aria-invalid={error ? true : undefined}
          aria-describedby={[errorId, hintId].filter(Boolean).join(' ') || undefined}
          {...input}
        />
        {action}
      </div>
      {error ? (
        <p className="field__error" id={errorId}>
          <Icon icon={CircleAlert} size={16} />
          <span>{error}</span>
        </p>
      ) : hint ? (
        <p className="field__hint" id={hintId}>
          {hint}
        </p>
      ) : null}
    </div>
  )
}

/** A password field with a show / hide button. Passwords are typed left to right in both languages. */
export function PasswordField(props: Omit<Props, 'type' | 'action'>) {
  const { t } = useTranslation()
  const [visible, setVisible] = useState(false)
  return (
    <TextField
      {...props}
      type={visible ? 'text' : 'password'}
      dir="ltr"
      autoCapitalize="none"
      spellCheck={false}
      action={
        <button
          type="button"
          className="field__action"
          onClick={() => setVisible((v) => !v)}
          aria-pressed={visible}
          aria-label={visible ? t('signIn.hidePassword') : t('signIn.showPassword')}
        >
          <Icon icon={visible ? EyeOff : Eye} />
        </button>
      }
    />
  )
}

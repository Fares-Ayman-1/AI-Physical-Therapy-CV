// Form rules shared by the account pages. They only help the user early; the API checks everything again
// (backend/app/core/security.py: 8-128 characters and a common-password list, no composition rules).
import type { TFunction } from 'i18next'

import { ApiError } from '../../api/client'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export const PASSWORD_MIN = 8
export const PASSWORD_MAX = 128

/** Message key for a problem with the e-mail field, or null. */
export function emailProblem(email: string): string | null {
  if (!email.trim()) return 'errors.required'
  return EMAIL.test(email.trim()) ? null : 'errors.invalidEmail'
}

/** Message key for a problem with a new password, or null. */
export function newPasswordProblem(password: string): string | null {
  if (!password) return 'errors.required'
  if (password.length < PASSWORD_MIN) return 'errors.passwordTooShort'
  if (password.length > PASSWORD_MAX) return 'errors.passwordTooLong'
  return null
}

/** Message key for the "repeat password" field, or null. */
export function repeatProblem(password: string, repeat: string): string | null {
  if (!repeat) return 'errors.required'
  return repeat === password ? null : 'errors.passwordsDiffer'
}

/** A readable message for a failed request: the API error code when we have words for it. */
export function requestError(error: unknown, t: TFunction, exists: (key: string) => boolean): string {
  const code = error instanceof ApiError ? error.code : 'generic'
  return exists(`errors.${code}`) ? t(`errors.${code}`) : t('errors.generic')
}

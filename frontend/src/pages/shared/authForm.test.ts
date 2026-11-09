import { describe, expect, it } from 'vitest'

import en from '../../i18n/locales/en.json'
import { ApiError } from '../../api/client'
import { emailProblem, newPasswordProblem, repeatProblem, requestError } from './authForm'

const has = (key: string) => {
  let node: unknown = en
  for (const part of key.split('.')) node = (node as Record<string, unknown> | undefined)?.[part]
  return typeof node === 'string'
}

describe('account form rules', () => {
  it('checks the e-mail', () => {
    expect(emailProblem('')).toBe('errors.required')
    expect(emailProblem('  ')).toBe('errors.required')
    expect(emailProblem('salma')).toBe('errors.invalidEmail')
    expect(emailProblem('salma@clinic')).toBe('errors.invalidEmail')
    expect(emailProblem(' salma.adel@example.com ')).toBeNull()
  })

  it('checks a new password the way the API does: length only, 8 to 128', () => {
    expect(newPasswordProblem('')).toBe('errors.required')
    expect(newPasswordProblem('1234567')).toBe('errors.passwordTooShort')
    expect(newPasswordProblem('12345678')).toBeNull()
    expect(newPasswordProblem('a'.repeat(128))).toBeNull()
    expect(newPasswordProblem('a'.repeat(129))).toBe('errors.passwordTooLong')
  })

  it('checks the repeated password', () => {
    expect(repeatProblem('a-good-password', '')).toBe('errors.required')
    expect(repeatProblem('a-good-password', 'a-good-passw0rd')).toBe('errors.passwordsDiffer')
    expect(repeatProblem('a-good-password', 'a-good-password')).toBeNull()
  })

  it('has words for every key it returns', () => {
    for (const key of ['errors.required', 'errors.invalidEmail', 'errors.passwordTooShort', 'errors.passwordTooLong', 'errors.passwordsDiffer'])
      expect(has(key), key).toBe(true)
  })

  it('turns API errors into messages, with a fallback', () => {
    const t = ((key: string) => `T:${key}`) as never
    expect(requestError(new ApiError(400, 'invalid_link', 'x'), t, has)).toBe('T:errors.invalid_link')
    expect(requestError(new ApiError(429, 'rate_limited', 'x'), t, has)).toBe('T:errors.rate_limited')
    expect(requestError(new ApiError(500, 'something_new', 'x'), t, has)).toBe('T:errors.generic')
    expect(requestError(new TypeError('boom'), t, has)).toBe('T:errors.generic')
  })
})

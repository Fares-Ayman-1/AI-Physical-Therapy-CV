import type { User } from '../api/types'

/** The first page after sign-in for this user (path without the language prefix). */
export function homePath(user: User): string {
  if (user.role === 'therapist') return '/therapist/dashboard'
  return user.needs_consent ? '/patient/welcome' : '/patient/today'
}

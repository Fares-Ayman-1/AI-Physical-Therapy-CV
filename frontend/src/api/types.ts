// Shapes sent by the API (backend/app/schemas). Only what the frontend reads.
import type { Lang } from '../i18n/config'

export type Role = 'patient' | 'therapist'

export type User = {
  id: string
  email: string
  role: Role
  full_name: string
  preferred_language: Lang
  email_verified_at: string | null
  needs_consent: boolean
}

export type Session = {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  user: User
}

export type Page<T> = {
  data: T[]
  pagination: { limit: number; offset: number; total: number }
}

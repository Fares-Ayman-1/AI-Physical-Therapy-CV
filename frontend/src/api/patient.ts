// The patient's API calls (backend/app/routers/me.py, sessions.py, exercises.py). Names and texts come back
// in the page's language (?lang=), so English and Arabic pages always match their content.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import type { Lang } from '../i18n/config'
import { useLang } from '../i18n/useLang'
import { api } from './client'
import type { Page, User } from './types'

export type TodayExercise = {
  plan_exercise_id: string
  exercise_id: string
  exercise_code: string
  exercise_name: string
  camera_view: 'side' | 'front'
  side: 'left' | 'right' | 'both'
  sets: number
  reps: number
  target_angle: number | null
  rest_seconds: number
  done_today: { session_id: string; score: number } | null
}

export type Today = {
  date: string
  therapist_name: string
  condition: string
  affected_side: 'left' | 'right' | 'both'
  plan_id: string | null
  week: number | null
  weeks: number | null
  days_done: number
  days_planned: number
  exercises: TodayExercise[]
  last_session: { id: string; exercise_name: string; started_at: string; reps_total: number; reps_correct: number; pain: number | null } | null
}

export type PlanRow = {
  id: string
  week_no: number
  exercise_id: string
  exercise_code: string
  exercise_name: string
  camera_view: 'side' | 'front'
  side: 'left' | 'right' | 'both'
  sets: number
  reps: number
  target_angle: number | null
  days_per_week: number
  rest_seconds: number
  sort_order: number
}

export type Plan = { id: string; start_date: string; weeks: number; current_week: number; rows: PlanRow[] }

export type SessionItem = {
  id: string
  started_at: string
  exercise_code: string
  exercise_name: string
  minutes: number
  reps_total: number
  reps_correct: number
  best_angle: number | null
  target_angle: number | null
  score: number
  pain: number | null
}

export type WeekPoint = { week_no: number; best_angle: number | null; avg_score: number | null; avg_pain: number | null; sessions: number }

export type Progress = {
  plan: { id: string; weeks: number; current_week: number } | null
  sessions_done: number
  sessions_planned: number
  average_pain: number | null
  exercises: { exercise_id: string; code: string; name: string; direction: 'increase' | 'decrease' | null; target_angle: number | null; weeks: WeekPoint[] }[]
}

export type Settings = {
  preferred_language: Lang
  voice_enabled: boolean
  voice_speed: 'slow' | 'normal' | 'fast'
  text_size: 'normal' | 'large' | 'extra_large'
  reminder_time: string | null
}

export type ExerciseDetail = {
  id: string
  code: string
  name: string
  camera_view: 'side' | 'front'
  measured_joint: string
  default_target_angle: number | null
  purpose: string | null
  muscles: string[]
  steps: string[]
  setup_hint: string | null
  demo_video_url: string | null
  rules: Record<string, unknown>
  rules_version: number
  mistakes: { code: string; dimension: string; weight: number; label: string; message: string }[]
}

export type RepIn = {
  set_no: number
  rep_no: number
  start_angle: number
  peak_angle: number
  duration_ms: number
  is_correct: boolean
  /** 0-100; null when not known */
  quality: number | null
  mistakes: string[]
  /** model B (the physiotherapist sees it): the exercise the rep looks like and its probability 0-1 */
  ai_exercise?: string | null
  ai_exercise_p?: number | null
  /** model E (the physiotherapist sees it): how normal the movement looks for the planned exercise, 0-1 */
  confidence?: number | null
}

export type SessionIn = {
  client_id: string
  plan_exercise_id: string
  started_at: string
  ended_at: string
  status: 'completed' | 'stopped_early'
  score: number
  avg_fps: number | null
  rules_version: number
  model_version: string
  /** model D: KIMORE's clinical score (10-50) of a mini squat or shoulder-raise session */
  clinical_score?: number | null
  reps: RepIn[]
}

export type SessionReport = {
  id: string
  patient_id: string
  patient_name: string
  exercise_id: string
  exercise_code: string
  exercise_name: string
  week_no: number
  started_at: string
  ended_at: string
  minutes: number
  status: string
  reps_total: number
  reps_correct: number
  best_angle: number | null
  target_angle: number | null
  score: number
  /** model D, filled for the physiotherapist only (KIMORE's scale, 10-50) */
  clinical_score: number | null
  pain: number | null
  reps: {
    rep: number; set_no: number; rep_no: number; peak_angle: number; is_correct: boolean; mistakes: string[]
    quality: number | null
    /** models B and E: filled for the physiotherapist only (null for the patient and older sessions) */
    ai_exercise: string | null; ai_exercise_p: number | null; confidence: number | null
  }[]
  mistakes: { code: string; label: string; dimension: string; count: number }[]
  summary: { lang: Lang; body: string; generated_by: string } | null
}

export type PainResult = { pain: number; note: string | null; stop_advised: boolean; alert_raised: boolean }

const withLang = (path: string, lang: Lang) => `${path}${path.includes('?') ? '&' : '?'}lang=${lang}`

export function useToday() {
  const lang = useLang()
  return useQuery({ queryKey: ['me', 'today', lang], queryFn: () => api<Today>(withLang('/me/today', lang)) })
}

/** The active plan, or null when the physiotherapist has not published one yet. */
export function usePlan() {
  const lang = useLang()
  return useQuery({
    queryKey: ['me', 'plan', lang],
    queryFn: () => api<Plan>(withLang('/me/plan', lang)).catch((e) => (e?.status === 404 ? null : Promise.reject(e))),
  })
}

export function useMySessions(limit = 20) {
  const lang = useLang()
  return useQuery({
    queryKey: ['me', 'sessions', lang, limit],
    queryFn: () => api<Page<SessionItem>>(withLang(`/me/sessions?limit=${limit}`, lang)),
  })
}

export function useProgress() {
  const lang = useLang()
  return useQuery({ queryKey: ['me', 'progress', lang], queryFn: () => api<Progress>(withLang('/me/progress', lang)) })
}

export function useSettings() {
  return useQuery({ queryKey: ['me', 'settings'], queryFn: () => api<Settings>('/me/settings'), staleTime: 5 * 60_000 })
}

export function useUpdateSettings() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (change: Partial<Settings>) => api<Settings>('/me/settings', { method: 'PATCH', body: change }),
    onSuccess: (settings) => client.setQueryData(['me', 'settings'], settings),
  })
}

export function useExercise(id: string | undefined) {
  const lang = useLang()
  return useQuery({
    queryKey: ['exercise', id, lang],
    queryFn: () => api<ExerciseDetail>(withLang(`/exercises/${id}`, lang)),
    enabled: Boolean(id),
    staleTime: 10 * 60_000,
  })
}

export function useSessionReport(id: string | undefined, lang: Lang) {
  return useQuery({
    queryKey: ['session', id, lang],
    queryFn: () => api<SessionReport>(withLang(`/sessions/${id}`, lang)),
    enabled: Boolean(id),
    // The AI summary is written just after saving: while a new session still has the template's, ask again
    refetchInterval: (query) => (waitingForAiSummary(query.state.data) ? 3000 : false),
  })
}

/** A session that ended under a minute ago and still shows the template's summary may get the AI's any second. */
export function waitingForAiSummary(report: SessionReport | undefined, now = Date.now()) {
  if (!report?.summary || !report.summary.generated_by.startsWith('summary-template')) return false
  return now - new Date(report.ended_at).getTime() < 60_000
}

export const giveConsent = () =>
  api<User>('/me/consents', { method: 'POST', body: { data_sharing: true, privacy_notice: true } })

export const saveSession = (body: SessionIn) => api<SessionReport>('/sessions', { method: 'POST', body })

export const savePain = (sessionId: string, pain: number, note: string | null) =>
  api<PainResult>(`/sessions/${sessionId}/pain`, { method: 'POST', body: { pain, note } })

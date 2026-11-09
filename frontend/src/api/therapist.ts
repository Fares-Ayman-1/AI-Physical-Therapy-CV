// The physiotherapist's API calls (backend/app/routers/monitoring.py, patients.py, plans.py, exercises.py).
// Every list is paginated; the API returns another physiotherapist's patient as 404.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import type { Lang } from '../i18n/config'
import { useLang } from '../i18n/useLang'
import { api } from './client'
import type { Progress, SessionItem } from './patient'
import type { Page } from './types'

export type Side = 'left' | 'right' | 'both'
export type PatientStatus = 'on_track' | 'needs_attention' | 'alert' | 'no_plan'

export type Alert = {
  id: string
  patient_id: string
  patient_name: string
  rule_code: string
  rule_name: string
  severity: 'high' | 'medium'
  message: string
  session_id: string | null
  created_at: string
  resolved_at: string | null
  resolved_by_name: string | null
  resolution_note: string | null
}

export type AlertRule = { id: string; code: string; name: string; description: string; severity: 'high' | 'medium'; params: Record<string, unknown>; is_active: boolean }

export type Dashboard = {
  active_patients: number
  adherence: number | null
  sessions_today: number
  open_alerts: number
  attention: Alert[]
  recent_sessions: { session_id: string; patient_id: string; patient_name: string; exercise_name: string; reps_total: number; reps_correct: number; score: number; pain: number | null; started_at: string }[]
  most_mistakes: { exercise_code: string; exercise_name: string; reps_with_mistakes: number; most_common: string | null }[]
  adherence_by_patient: { patient_id: string; patient_name: string; adherence: number | null }[]
}

export type PatientItem = {
  id: string
  full_name: string
  condition: string
  affected_side: Side
  plan: { id: string; week: number; weeks: number; start_date: string } | null
  adherence: number | null
  last_session_at: string | null
  recent_accuracy: number | null
  recent_pain: number | null
  open_alerts: number
  status: PatientStatus
  invitation_pending: boolean
}

export type Patient = PatientItem & {
  email: string
  phone: string | null
  date_of_birth: string | null
  age: number | null
  preferred_language: Lang
  created_at: string
}

export type NewPatient = {
  full_name: string
  email: string
  phone: string | null
  date_of_birth: string | null
  condition: string
  affected_side: Side
  preferred_language: Lang
}

export type PlanRowOut = {
  id: string
  week_no: number
  exercise_id: string
  exercise_code: string
  exercise_name: string
  camera_view: 'side' | 'front'
  side: Side
  sets: number
  reps: number
  target_angle: number | null
  days_per_week: number
  rest_seconds: number
  progression_rule: string | null
  sort_order: number
}

export type PlanOut = {
  id: string
  patient_id: string
  status: 'draft' | 'active' | 'completed' | 'archived'
  start_date: string
  weeks: number
  published_at: string | null
  current_week: number
  locked_weeks: number[]
  rows: PlanRowOut[]
}

export type PlanRowIn = Omit<PlanRowOut, 'id' | 'exercise_code' | 'exercise_name' | 'camera_view'>
export type PlanIn = { start_date: string; weeks: number; rows: PlanRowIn[] }

export type LibraryExercise = { id: string; code: string; name: string; camera_view: 'side' | 'front'; measured_joint: string; default_target_angle: number | null; is_active: boolean }

export type Note = { id: string; body: string; session_id: string | null; author_name: string; created_at: string }

const withLang = (path: string, lang: Lang) => `${path}${path.includes('?') ? '&' : '?'}lang=${lang}`

export function useDashboard() {
  const lang = useLang()
  return useQuery({ queryKey: ['t', 'dashboard', lang], queryFn: () => api<Dashboard>(withLang('/dashboard', lang)), refetchInterval: 60_000 })
}

/** All of my patients (up to 100; TODO-PRODUCTION 11 covers larger lists). Filtered and sorted on the page. */
export function usePatients(search: string) {
  return useQuery({
    queryKey: ['t', 'patients', search],
    queryFn: () => api<Page<PatientItem>>(`/patients?limit=100${search ? `&search=${encodeURIComponent(search)}` : ''}`),
  })
}

export function usePatient(id: string | undefined) {
  return useQuery({ queryKey: ['t', 'patient', id], queryFn: () => api<Patient>(`/patients/${id}`), enabled: Boolean(id) })
}

export function usePatientProgress(id: string | undefined) {
  const lang = useLang()
  return useQuery({ queryKey: ['t', 'progress', id, lang], queryFn: () => api<Progress>(withLang(`/patients/${id}/progress`, lang)), enabled: Boolean(id) })
}

export function usePatientSessions(id: string | undefined, limit: number, offset = 0) {
  const lang = useLang()
  return useQuery({
    queryKey: ['t', 'sessions', id, lang, limit, offset],
    queryFn: () => api<Page<SessionItem>>(withLang(`/patients/${id}/sessions?limit=${limit}&offset=${offset}`, lang)),
    enabled: Boolean(id),
  })
}

export function usePatientPlans(id: string | undefined) {
  const lang = useLang()
  return useQuery({ queryKey: ['t', 'plans', id, lang], queryFn: () => api<Page<PlanOut>>(withLang(`/patients/${id}/plans?limit=10`, lang)), enabled: Boolean(id) })
}

export function useNotes(id: string | undefined) {
  return useQuery({ queryKey: ['t', 'notes', id], queryFn: () => api<Page<Note>>(`/patients/${id}/notes?limit=50`), enabled: Boolean(id) })
}

export function useAddNote(patientId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { body: string; session_id?: string | null }) => api<Note>(`/patients/${patientId}/notes`, { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['t', 'notes', patientId] }),
  })
}

export function useLibrary() {
  const lang = useLang()
  return useQuery({ queryKey: ['t', 'library', lang], queryFn: () => api<Page<LibraryExercise>>(withLang('/exercises?limit=100', lang)), staleTime: 10 * 60_000 })
}

export function useAlerts(status: 'open' | 'resolved') {
  return useQuery({ queryKey: ['t', 'alerts', status], queryFn: () => api<Page<Alert>>(`/alerts?status=${status}&limit=100`) })
}

export function useAlertRules() {
  return useQuery({ queryKey: ['t', 'alert-rules'], queryFn: () => api<Page<AlertRule>>('/alert-rules?limit=50'), staleTime: 10 * 60_000 })
}

export function useResolveAlert() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, note }: { id: string; note: string | null }) => api<Alert>(`/alerts/${id}/resolve`, { method: 'POST', body: { note } }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['t'] }).then(() => client.invalidateQueries({ queryKey: ['alerts'] })),
  })
}

export const createPatient = (body: NewPatient) => api<Patient>('/patients', { method: 'POST', body })
export const resendInvitation = (id: string) => api(`/patients/${id}/invitation`, { method: 'POST' })
export const createPlan = (patientId: string, body: PlanIn, lang: Lang) => api<PlanOut>(withLang(`/patients/${patientId}/plans`, lang), { method: 'POST', body })
export const updatePlan = (planId: string, body: PlanIn, lang: Lang) => api<PlanOut>(withLang(`/plans/${planId}`, lang), { method: 'PUT', body })
export const publishPlan = (planId: string, lang: Lang) => api<PlanOut>(withLang(`/plans/${planId}/publish`, lang), { method: 'POST' })

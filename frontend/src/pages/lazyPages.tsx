// Pages loaded only when opened: the live session brings MediaPipe; progress, the patient profile and the
// session report bring the chart library; the plan builder is large and only physiotherapists need it.
import type { ComponentType, LazyExoticComponent } from 'react'
import { lazy, Suspense } from 'react'

import { LoadingScreen } from '../components/LoadingScreen'

const ExerciseSession = lazy(() => import('./patient/session/ExerciseSession'))
const Progress = lazy(() => import('./patient/Progress'))
const PatientProfile = lazy(() => import('./therapist/PatientProfile'))
const SessionReport = lazy(() => import('./therapist/SessionReport'))
const PlanBuilder = lazy(() => import('./therapist/PlanBuilder'))

function Later({ page: Page }: { page: LazyExoticComponent<ComponentType> }) {
  return (
    <Suspense fallback={<LoadingScreen />}>
      <Page />
    </Suspense>
  )
}

export const LazyExerciseSession = () => <Later page={ExerciseSession} />
export const LazyProgress = () => <Later page={Progress} />
export const LazyPatientProfile = () => <Later page={PatientProfile} />
export const LazySessionReport = () => <Later page={SessionReport} />
export const LazyPlanBuilder = () => <Later page={PlanBuilder} />

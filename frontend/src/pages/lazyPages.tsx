// Pages loaded only when opened: the live session brings MediaPipe, the progress page the chart library.
import { lazy, Suspense } from 'react'

import { LoadingScreen } from '../components/LoadingScreen'

const ExerciseSession = lazy(() => import('./patient/session/ExerciseSession'))
const Progress = lazy(() => import('./patient/Progress'))

export function LazyExerciseSession() {
  return (
    <Suspense fallback={<LoadingScreen />}>
      <ExerciseSession />
    </Suspense>
  )
}

export function LazyProgress() {
  return (
    <Suspense fallback={<LoadingScreen />}>
      <Progress />
    </Suspense>
  )
}

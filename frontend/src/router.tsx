// Every page is under /en or /ar (SPEC.md §3). Paths below are written without the language prefix.
import { createBrowserRouter, Navigate } from 'react-router-dom'

import { RequireRole } from './auth/RequireRole'
import { LangLayout, RootRedirect } from './layouts/LangLayout'
import { PatientLayout } from './layouts/PatientLayout'
import { TherapistLayout } from './layouts/TherapistLayout'
import { Landing } from './pages/landing/Landing'
import { LazyExerciseSession, LazyPatientProfile, LazyPlanBuilder, LazyProgress, LazySessionReport } from './pages/lazyPages'
import { ExerciseGuide } from './pages/patient/ExerciseGuide'
import { PainCheck } from './pages/patient/PainCheck'
import { PatientArea } from './pages/patient/PatientArea'
import { SessionSummary } from './pages/patient/SessionSummary'
import { Settings } from './pages/patient/Settings'
import { Today } from './pages/patient/Today'
import { Welcome } from './pages/patient/Welcome'
import { AcceptInvitation } from './pages/shared/AcceptInvitation'
import { ForgotPassword } from './pages/shared/ForgotPassword'
import { NotFound } from './pages/shared/NotFound'
import { Privacy } from './pages/shared/Privacy'
import { ResetPassword } from './pages/shared/ResetPassword'
import { RouteError } from './pages/shared/RouteError'
import { SignIn } from './pages/shared/SignIn'
import { SignUp } from './pages/shared/SignUp'
import { VerifyEmail } from './pages/shared/VerifyEmail'
import { Alerts } from './pages/therapist/Alerts'
import { Dashboard } from './pages/therapist/Dashboard'
import { Patients } from './pages/therapist/Patients'

export const router = createBrowserRouter([
  { path: '/', element: <RootRedirect /> },
  {
    path: '/:lang',
    element: <LangLayout />,
    // a crash or a page whose code cannot load (e.g. after a new version went live): a reload page, not a blank one
    errorElement: <RouteError />,
    children: [
      { index: true, element: <Landing /> },
      { path: 'sign-in', element: <SignIn /> },
      { path: 'sign-up', element: <SignUp /> },
      // the paths below are the links in the e-mails (backend/app/services/auth_service.py, link_url)
      { path: 'verify-email', element: <VerifyEmail /> },
      { path: 'accept-invitation', element: <AcceptInvitation /> },
      { path: 'forgot-password', element: <ForgotPassword /> },
      { path: 'reset-password', element: <ResetPassword /> },
      { path: 'privacy', element: <Privacy /> },
      {
        path: 'patient',
        element: <RequireRole role="patient" />,
        children: [
          {
            element: <PatientArea />,
            children: [
              { path: 'welcome', element: <Welcome /> },
              // the exercise flow has its own top bars, without the tabs
              { path: 'exercise/:rowId', element: <ExerciseGuide /> },
              { path: 'exercise/:rowId/session', element: <LazyExerciseSession /> },
              { path: 'session/:sessionId/pain', element: <PainCheck /> },
              { path: 'session/:sessionId', element: <SessionSummary /> },
              {
                element: <PatientLayout />,
                children: [
                  { index: true, element: <Navigate to="today" replace /> },
                  { path: 'today', element: <Today /> },
                  { path: 'progress', element: <LazyProgress /> },
                  { path: 'settings', element: <Settings /> },
                ],
              },
            ],
          },
        ],
      },
      {
        path: 'therapist',
        element: <RequireRole role="therapist" />,
        children: [
          {
            element: <TherapistLayout />,
            children: [
              { index: true, element: <Navigate to="dashboard" replace /> },
              { path: 'dashboard', element: <Dashboard /> },
              { path: 'patients', element: <Patients /> },
              { path: 'patients/:id', element: <LazyPatientProfile /> },
              { path: 'patients/:id/plan', element: <LazyPlanBuilder /> },
              { path: 'sessions/:id', element: <LazySessionReport /> },
              { path: 'alerts', element: <Alerts /> },
            ],
          },
        ],
      },
      { path: '*', element: <NotFound /> },
    ],
  },
])

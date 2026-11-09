// Every page is under /en or /ar (SPEC.md §3). Paths below are written without the language prefix.
import { createBrowserRouter, Navigate } from 'react-router-dom'

import { RequireRole } from './auth/RequireRole'
import { LangLayout, RootRedirect } from './layouts/LangLayout'
import { PatientLayout } from './layouts/PatientLayout'
import { TherapistLayout } from './layouts/TherapistLayout'
import { Placeholder, SignOutButton } from './pages/Placeholder'
import { AcceptInvitation } from './pages/shared/AcceptInvitation'
import { ForgotPassword } from './pages/shared/ForgotPassword'
import { NotFound } from './pages/shared/NotFound'
import { ResetPassword } from './pages/shared/ResetPassword'
import { SignIn } from './pages/shared/SignIn'
import { SignUp } from './pages/shared/SignUp'
import { VerifyEmail } from './pages/shared/VerifyEmail'

export const router = createBrowserRouter([
  { path: '/', element: <RootRedirect /> },
  {
    path: '/:lang',
    element: <LangLayout />,
    children: [
      // S1 landing page comes in a later step; until then the start page is sign-in.
      { index: true, element: <Navigate to="sign-in" replace /> },
      { path: 'sign-in', element: <SignIn /> },
      { path: 'sign-up', element: <SignUp /> },
      // the paths below are the links in the e-mails (backend/app/services/auth_service.py, link_url)
      { path: 'verify-email', element: <VerifyEmail /> },
      { path: 'accept-invitation', element: <AcceptInvitation /> },
      { path: 'forgot-password', element: <ForgotPassword /> },
      { path: 'reset-password', element: <ResetPassword /> },
      {
        path: 'patient',
        element: <RequireRole role="patient" />,
        children: [
          { path: 'welcome', element: <Placeholder titleKey="pages.welcome" /> },
          {
            element: <PatientLayout />,
            children: [
              { index: true, element: <Navigate to="today" replace /> },
              { path: 'today', element: <Placeholder titleKey="pages.today" /> },
              { path: 'progress', element: <Placeholder titleKey="pages.progress" /> },
              {
                path: 'settings',
                element: (
                  <Placeholder titleKey="pages.settings">
                    <SignOutButton />
                  </Placeholder>
                ),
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
              { path: 'dashboard', element: <Placeholder titleKey="pages.dashboard" /> },
              { path: 'patients', element: <Placeholder titleKey="pages.patients" /> },
              { path: 'alerts', element: <Placeholder titleKey="pages.alerts" /> },
            ],
          },
        ],
      },
      { path: '*', element: <NotFound /> },
    ],
  },
])

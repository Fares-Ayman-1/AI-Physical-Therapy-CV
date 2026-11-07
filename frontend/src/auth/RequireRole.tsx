// Guards the patient and physiotherapist areas. The API checks every request again; this only decides
// which page to show.
import { Navigate, Outlet, useLocation } from 'react-router-dom'

import type { Role } from '../api/types'
import { LoadingScreen } from '../components/LoadingScreen'
import { localeHref } from '../i18n/href'
import { useLang } from '../i18n/useLang'
import { useAuth } from './context'
import { homePath } from './homePath'

export function RequireRole({ role }: { role: Role }) {
  const auth = useAuth()
  const lang = useLang()
  const location = useLocation()

  if (auth.status === 'loading') return <LoadingScreen />
  if (auth.status === 'signedOut') {
    // Remember the page (state, not the URL, so it cannot be used as an open redirect).
    return <Navigate to={localeHref('/sign-in', lang)} replace state={{ from: location.pathname + location.search, ended: auth.ended }} />
  }
  if (auth.user.role !== role) return <Navigate to={localeHref(homePath(auth.user), lang)} replace />
  return <Outlet />
}

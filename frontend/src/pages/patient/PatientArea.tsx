// Wraps every patient page: consent comes first (P1), the text size from Settings applies everywhere, and a
// session that could not be saved earlier is sent again.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useSettings } from '../../api/patient'
import { useAuth } from '../../auth/context'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { sendLeftover } from '../../live/pending'

export function PatientArea() {
  const auth = useAuth()
  const lang = useLang()
  const location = useLocation()
  const settings = useSettings()
  const queryClient = useQueryClient()
  const size = settings.data?.text_size ?? 'normal'

  useEffect(() => {
    document.documentElement.dataset.textSize = size
    return () => {
      delete document.documentElement.dataset.textSize
    }
  }, [size])

  useEffect(() => {
    void sendLeftover().then((sent) => {
      if (sent) void queryClient.invalidateQueries({ queryKey: ['me'] })
    })
  }, [queryClient])

  const welcome = localeHref('/patient/welcome', lang)
  if (auth.status === 'signedIn' && auth.user.needs_consent && location.pathname !== welcome) {
    return <Navigate to={welcome} replace />
  }
  return <Outlet />
}

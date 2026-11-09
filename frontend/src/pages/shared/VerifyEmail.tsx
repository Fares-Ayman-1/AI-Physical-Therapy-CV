// The link in the sign-up e-mail: /:lang/verify-email?token=... It confirms the address once, then offers
// sign-in. An old or used link explains how to get a new one (a correct sign-in sends it).
import { CircleCheck, LoaderCircle, MailX } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation, useNavigate } from 'react-router-dom'

import { api } from '../../api/client'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { AuthLayout, AuthState } from './AuthLayout'
import type { SignInState } from './SignIn'
import { useLinkToken } from './useLinkToken'

type Status = 'checking' | 'done' | 'failed'

export function VerifyEmail() {
  const { t } = useTranslation()
  const lang = useLang()
  const token = useLinkToken()
  const location = useLocation()
  const navigate = useNavigate()
  // A reload after success keeps showing success (the used link would fail now).
  const confirmed = Boolean((location.state as { confirmed?: boolean } | null)?.confirmed)
  const [status, setStatus] = useState<Status>(confirmed ? 'done' : token ? 'checking' : 'failed')
  const sent = useRef(false) // the link works once: never send it twice (React runs effects twice in development)
  usePageTitle(t('verifyEmail.pageTitle'))

  useEffect(() => {
    if (!token || confirmed || sent.current) return
    sent.current = true
    api('/auth/verify-email', { method: 'POST', auth: false, body: { token } }).then(
      () => {
        setStatus('done')
        navigate(location.pathname, { replace: true, state: { confirmed: true } })
      },
      () => setStatus('failed'),
    )
  }, [token, confirmed, navigate, location.pathname])

  const signIn = localeHref('/sign-in', lang)
  return (
    <AuthLayout>
      <section className="auth__card card enter">
        {status === 'checking' ? (
          <AuthState icon={<Icon icon={LoaderCircle} size={28} className="spin" />} title={t('verifyEmail.checking')}>
            {null}
          </AuthState>
        ) : status === 'done' ? (
          <AuthState icon={<Icon icon={CircleCheck} size={28} />} tone="good" title={t('verifyEmail.doneTitle')}>
            <p>{t('verifyEmail.doneBody')}</p>
            <Button to={signIn} state={{ role: 'therapist' } satisfies SignInState}>
              {t('verifyEmail.signIn')}
            </Button>
          </AuthState>
        ) : (
          <AuthState icon={<Icon icon={MailX} size={28} />} tone="error" title={t('verifyEmail.failedTitle')}>
            <p>{t('verifyEmail.failedBody')}</p>
            <Button to={signIn} state={{ role: 'therapist' } satisfies SignInState}>
              {t('verifyEmail.signIn')}
            </Button>
          </AuthState>
        )}
      </section>
    </AuthLayout>
  )
}

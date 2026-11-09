// S2 Sign in (design/screens/shared/02-sign-in). Phone: one card. Desktop: navy story panel + the form.
import { ArrowRight, Lock, Mail, Stethoscope, User } from 'lucide-react'
import type { FormEvent } from 'react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'

import type { Role, User as AppUser } from '../../api/types'
import { useAuth } from '../../auth/context'
import { homePath } from '../../auth/homePath'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { LoadingScreen } from '../../components/LoadingScreen'
import { Notice } from '../../components/Notice'
import { SegmentedControl } from '../../components/SegmentedControl'
import { PasswordField, TextField } from '../../components/TextField'
import { normaliseDigits } from '../../i18n/format'
import { localeHref, stripLang } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { AuthLayout } from './AuthLayout'
import { emailProblem, requestError } from './authForm'

type Errors = { email?: string; password?: string; form?: string }

/** What another page can pass on when it sends the user here. */
export type SignInState = {
  from?: string
  ended?: boolean
  role?: Role
  notice?: 'passwordChanged' | 'emailConfirmed'
} | null

export function SignIn() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const state = location.state as SignInState
  usePageTitle(t('signIn.pageTitle'))

  const [role, setRole] = useState<Role>(state?.role ?? 'patient')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const emailRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)

  // Back to the page that asked for a login, but only inside this user's own area.
  const destination = (user: AppUser) => {
    const from = state?.from ? stripLang(state.from) : ''
    return localeHref(from.startsWith(`/${user.role}/`) ? from : homePath(user), lang)
  }

  if (auth.status === 'loading') return <LoadingScreen />
  if (auth.status === 'signedIn' && !busy) return <Navigate to={destination(auth.user)} replace />

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const emailKey = emailProblem(email)
    const found: Errors = {
      email: emailKey ? t(emailKey) : undefined,
      password: password ? undefined : t('errors.required'),
    }
    setErrors(found)
    if (found.email) return emailRef.current?.focus()
    if (found.password) return passwordRef.current?.focus()

    setBusy(true)
    try {
      const user = await auth.signIn(email.trim(), password, role)
      navigate(destination(user), { replace: true })
    } catch (e) {
      setErrors({ form: requestError(e, t, (key) => i18n.exists(key)) })
      setBusy(false)
    }
  }

  const notice = errors.form ? null : state?.notice ? (
    <Notice tone="success" live>
      {t(`signIn.${state.notice}`)}
    </Notice>
  ) : state?.ended ? (
    <Notice>{t('errors.sessionEnded')}</Notice>
  ) : null

  return (
    <AuthLayout>
      <section className="auth__card card enter" aria-labelledby="signin-title">
        <h1 id="signin-title" className="auth__title">
          {t('signIn.welcome')}
        </h1>
        <p className="auth__intro">{t('signIn.intro')}</p>
        {notice}

        <form className="auth__form" onSubmit={submit} noValidate>
          <SegmentedControl
            legend={t('signIn.role')}
            name="role"
            value={role}
            onChange={setRole}
            options={[
              { value: 'patient', label: t('signIn.rolePatient'), icon: User },
              { value: 'therapist', label: t('signIn.roleTherapist'), icon: Stethoscope },
            ]}
          />
          <TextField
            ref={emailRef}
            label={t('signIn.email')}
            icon={Mail}
            type="email"
            name="email"
            dir="ltr"
            inputMode="email"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            value={email}
            onChange={(e) => setEmail(normaliseDigits(e.target.value))}
            error={errors.email}
            required
          />
          <PasswordField
            ref={passwordRef}
            label={t('signIn.password')}
            labelAction={<Link to={localeHref('/forgot-password', lang)}>{t('signIn.forgot')}</Link>}
            icon={Lock}
            name="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={errors.password}
            required
          />
          {errors.form ? (
            <Notice tone="error" live>
              {errors.form}
            </Notice>
          ) : null}
          <Button type="submit" size="lg" block loading={busy}>
            {busy ? t('signIn.submitting') : t('signIn.submit')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
        </form>

        {role === 'patient' ? (
          <Notice title={t('signIn.newPatientTitle')}>{t('signIn.newPatientBody')}</Notice>
        ) : (
          <p className="auth__alt">
            {t('signIn.newTherapistTitle')}{' '}
            <Link to={localeHref('/sign-up', lang)}>{t('signIn.newTherapistLink')}</Link>
          </p>
        )}
      </section>
    </AuthLayout>
  )
}

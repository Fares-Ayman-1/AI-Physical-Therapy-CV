// S2 Sign in (design/screens/shared/02-sign-in). Phone: one card. Desktop: navy story panel + the form.
import { ArrowRight, Lock, Mail, Stethoscope, User } from 'lucide-react'
import type { FormEvent } from 'react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'

import { ApiError } from '../../api/client'
import type { Role, User as AppUser } from '../../api/types'
import { useAuth } from '../../auth/context'
import { homePath } from '../../auth/homePath'
import { BrandMark } from '../../components/BrandMark'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import { LoadingScreen } from '../../components/LoadingScreen'
import { Notice, PrivacyNote } from '../../components/Notice'
import { SegmentedControl } from '../../components/SegmentedControl'
import { PasswordField, TextField } from '../../components/TextField'
import { formatNumber, normaliseDigits } from '../../i18n/format'
import { localeHref, stripLang } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import './sign-in.css'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

type Errors = { email?: string; password?: string; form?: string }
type FromState = { from?: string; ended?: boolean } | null

export function SignIn() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const state = location.state as FromState
  usePageTitle(t('signIn.pageTitle'))

  const [role, setRole] = useState<Role>('patient')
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
    const found: Errors = {}
    if (!email.trim()) found.email = t('errors.required')
    else if (!EMAIL.test(email.trim())) found.email = t('errors.invalidEmail')
    if (!password) found.password = t('errors.required')
    setErrors(found)
    if (found.email) return emailRef.current?.focus()
    if (found.password) return passwordRef.current?.focus()

    setBusy(true)
    try {
      const user = await auth.signIn(email.trim(), password, role)
      navigate(destination(user), { replace: true })
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'generic'
      setErrors({ form: i18n.exists(`errors.${code}`) ? t(`errors.${code}`) : t('errors.generic') })
      setBusy(false)
    }
  }

  return (
    <div className="signin">
      <aside className="signin__story">
        <BrandMark to={localeHref('/', lang)} onDark />
        <div className="signin__story-body">
          <span className="signin__pill">{t('signIn.heroPill')}</span>
          <h2 className="signin__headline">{t('signIn.heroTitle')}</h2>
          <p className="signin__lead">{t('signIn.heroBody')}</p>
          <KneeFigure label={t('signIn.heroTarget', { angle: t('units.degrees', { value: formatNumber(110, lang) }) })} />
        </div>
        <p className="signin__story-privacy">
          <Icon icon={Lock} size={16} />
          <span>{t('privacy.long')}</span>
        </p>
      </aside>

      <div className="signin__main">
        <header className="signin__top">
          <span className="signin__top-brand">
            <BrandMark to={localeHref('/', lang)} />
          </span>
          <LanguageSwitch />
        </header>

        <main className="signin__center">
          <section className="signin__card card enter" aria-labelledby="signin-title">
            <h1 id="signin-title" className="signin__title">
              {t('signIn.welcome')}
            </h1>
            <p className="signin__intro">{t('signIn.intro')}</p>

            {state?.ended && !errors.form ? <Notice>{t('errors.sessionEnded')}</Notice> : null}

            <form className="signin__form" onSubmit={submit} noValidate>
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
              <p className="signin__alt">
                {t('signIn.newTherapistTitle')}{' '}
                <Link to={localeHref('/sign-up', lang)}>{t('signIn.newTherapistLink')}</Link>
              </p>
            )}
          </section>
        </main>

        <footer className="signin__footer">
          <span className="signin__footer-privacy">
            <PrivacyNote short />
          </span>
          <p>{t('app.disclaimer')}</p>
        </footer>
      </div>
    </div>
  )
}

/** The story panel's picture: a seated knee extension with the joints and the angle arc (110°). */
function KneeFigure({ label }: { label: string }) {
  return (
    <figure className="signin__figure">
      <span className="signin__target">{label}</span>
      <svg viewBox="0 0 320 200" role="presentation" aria-hidden="true" focusable="false">
        <g className="figure-chair" strokeWidth="3" strokeLinecap="round" fill="none">
          <path d="M80 118h66M86 118l-6 56M140 118l6 56M80 118V62" />
          <path d="M40 176h240" strokeWidth="2" />
        </g>
        <g className="figure-bone" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <circle cx="112" cy="30" r="11" />
          <path d="M114 44l6 66M117 60l18 34M120 110l60 20M180 130l45 -55" />
        </g>
        <path className="figure-arc" d="M159.1 123A22 22 0 0 1 193.9 113" strokeWidth="3" strokeLinecap="round" fill="none" />
        <g className="figure-joint">
          <circle cx="120" cy="110" r="5" />
          <circle cx="180" cy="130" r="5.5" />
          <circle cx="225" cy="75" r="5" />
        </g>
      </svg>
    </figure>
  )
}

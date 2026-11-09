// S6 Reset password (design/screens/shared/06-reset-password): the link from the reset e-mail. Saving the
// new password signs this account out on every device, so the page ends at sign-in.
import { ArrowLeft, ArrowRight, KeyRound, MailX, RotateCcwKey } from 'lucide-react'
import type { FormEvent } from 'react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'

import { api, ApiError } from '../../api/client'
import { useAuth } from '../../auth/context'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { PasswordField } from '../../components/TextField'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { AuthLayout, AuthState } from './AuthLayout'
import { newPasswordProblem, repeatProblem, requestError } from './authForm'
import type { SignInState } from './SignIn'
import { useLinkToken } from './useLinkToken'

type Errors = { password?: string; repeat?: string; form?: string }

export function ResetPassword() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const navigate = useNavigate()
  const token = useLinkToken()
  usePageTitle(t('reset.pageTitle'))

  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [badLink, setBadLink] = useState(!token)
  const [busy, setBusy] = useState(false)
  const passwordRef = useRef<HTMLInputElement>(null)
  const repeatRef = useRef<HTMLInputElement>(null)
  const signIn = localeHref('/sign-in', lang)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const passwordKey = newPasswordProblem(password)
    const repeatKey = passwordKey ? null : repeatProblem(password, repeat)
    setErrors({ password: passwordKey ? t(passwordKey) : undefined, repeat: repeatKey ? t(repeatKey) : undefined })
    if (passwordKey) return passwordRef.current?.focus()
    if (repeatKey) return repeatRef.current?.focus()

    setBusy(true)
    try {
      await api('/auth/reset-password', { method: 'POST', auth: false, body: { token, password } })
      // Every login of this account was just ended on the server, this browser's included.
      if (auth.status === 'signedIn') await auth.signOut()
      navigate(signIn, { replace: true, state: { notice: 'passwordChanged' } satisfies SignInState })
    } catch (e) {
      const code = e instanceof ApiError ? e.code : ''
      if (code === 'invalid_link') setBadLink(true)
      else if (code === 'weak_password') setErrors({ password: t('errors.weak_password') })
      else setErrors({ form: requestError(e, t, (k) => i18n.exists(k)) })
      setBusy(false)
    }
  }

  if (badLink) {
    return (
      <AuthLayout>
        <section className="auth__card card enter">
          <AuthState icon={<Icon icon={MailX} size={28} />} tone="error" title={t('reset.invalidTitle')}>
            <p>{t('reset.invalidBody')}</p>
            <Button to={localeHref('/forgot-password', lang)}>{t('reset.requestNew')}</Button>
            <Link to={signIn} className="auth__link-back">
              <Icon icon={ArrowLeft} size={18} directional />
              {t('common.backToSignIn')}
            </Link>
          </AuthState>
        </section>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout>
      <section className="auth__card card enter" aria-labelledby="reset-title">
        <h1 id="reset-title" className="auth__title">
          {t('reset.title')}
        </h1>
        <p className="auth__intro">{t('reset.intro')}</p>

        <form className="auth__form" onSubmit={submit} noValidate>
          <PasswordField
            ref={passwordRef}
            label={t('reset.newPassword')}
            icon={KeyRound}
            name="new-password"
            autoComplete="new-password"
            hint={t('common.passwordHint')}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={errors.password}
            required
          />
          <PasswordField
            ref={repeatRef}
            label={t('reset.repeatPassword')}
            icon={RotateCcwKey}
            name="repeat-password"
            autoComplete="new-password"
            value={repeat}
            onChange={(e) => setRepeat(e.target.value)}
            error={errors.repeat}
            required
          />
          {errors.form ? (
            <Notice tone="error" live>
              {errors.form}
            </Notice>
          ) : null}
          <Button type="submit" size="lg" block loading={busy}>
            {t('reset.submit')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
        </form>
        <p className="auth__note">{t('reset.signOutNote')}</p>
        <Link to={signIn} className="auth__link-back">
          <Icon icon={ArrowLeft} size={18} directional />
          {t('common.backToSignIn')}
        </Link>
      </section>
    </AuthLayout>
  )
}

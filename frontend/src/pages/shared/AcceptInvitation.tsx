// S4 Accept invitation (design/screens/shared/04-accept-invitation): the link a physiotherapist's
// invitation e-mail opens. The patient chooses a password and is signed in; the welcome page (P1) follows.
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, KeyRound, LoaderCircle, Lock, Mail, MailX, RotateCcwKey, Stethoscope } from 'lucide-react'
import type { FormEvent } from 'react'
import { useRef, useState } from 'react'
import { Trans, useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'

import { api, ApiError } from '../../api/client'
import type { Session } from '../../api/types'
import { useAuth } from '../../auth/context'
import { homePath } from '../../auth/homePath'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { PasswordField, TextField } from '../../components/TextField'
import type { Lang } from '../../i18n/config'
import { formatDate } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { AuthLayout, AuthState } from './AuthLayout'
import { newPasswordProblem, repeatProblem, requestError } from './authForm'
import { useLinkToken } from './useLinkToken'

type Invitation = { email: string; full_name: string; therapist_name: string; preferred_language: Lang; expires_at: string }
type Errors = { password?: string; repeat?: string; form?: string }

export function AcceptInvitation() {
  const { t } = useTranslation()
  const lang = useLang()
  const token = useLinkToken()
  usePageTitle(t('invite.pageTitle'))

  const invitation = useQuery({
    queryKey: ['invitation', token],
    queryFn: () => api<Invitation>('/auth/invitations/lookup', { method: 'POST', body: { token }, auth: false }),
    enabled: Boolean(token),
    staleTime: Infinity,
  })

  let body
  if (token && invitation.isPending) {
    body = (
      <AuthState icon={<Icon icon={LoaderCircle} size={28} className="spin" />} title={t('invite.checking')}>
        {null}
      </AuthState>
    )
  } else if (!token || invitation.isError) {
    body = (
      <AuthState icon={<Icon icon={MailX} size={28} />} tone="error" title={t('invite.invalidTitle')}>
        <p>{t('invite.invalidBody')}</p>
        <Button variant="secondary" to={localeHref('/sign-in', lang)}>
          {t('common.backToSignIn')}
        </Button>
      </AuthState>
    )
  } else {
    body = <InvitationForm token={token} invitation={invitation.data!} />
  }

  return (
    <AuthLayout>
      <section className="auth__card card enter">
        {body}
      </section>
    </AuthLayout>
  )
}

function InvitationForm({ token, invitation }: { token: string; invitation: Invitation }) {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const passwordRef = useRef<HTMLInputElement>(null)
  const repeatRef = useRef<HTMLInputElement>(null)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const passwordKey = newPasswordProblem(password)
    const repeatKey = passwordKey ? null : repeatProblem(password, repeat)
    setErrors({ password: passwordKey ? t(passwordKey) : undefined, repeat: repeatKey ? t(repeatKey) : undefined })
    if (passwordKey) return passwordRef.current?.focus()
    if (repeatKey) return repeatRef.current?.focus()

    setBusy(true)
    try {
      const session = await api<Session>('/auth/accept-invitation', { method: 'POST', auth: false, body: { token, password } })
      const user = auth.startSession(session)
      navigate(localeHref(homePath(user), lang), { replace: true })
    } catch (e) {
      setErrors(e instanceof ApiError && e.code === 'weak_password'
        ? { password: t('errors.weak_password') }
        : { form: requestError(e, t, (key) => i18n.exists(key)) })
      setBusy(false)
    }
  }

  return (
    <>
      <div className="auth__invited">
        <span className="auth__invited-icon">
          <Icon icon={Stethoscope} />
        </span>
        <p>
          <Trans i18nKey="invite.invitedBy" values={{ name: invitation.therapist_name }} components={{ name: <bdi className="auth__strong" /> }} />
        </p>
      </div>
      <h1 className="auth__title">
        {t('invite.title')}
      </h1>
      <p className="auth__intro">{t('invite.intro')}</p>

      <form className="auth__form" onSubmit={submit} noValidate>
        {/* the e-mail is fixed by the invitation; it also lets password managers save the login */}
        <TextField label={t('invite.email')} icon={Mail} type="email" name="email" dir="ltr" autoComplete="username"
          value={invitation.email} readOnly action={<span className="field__action" aria-hidden="true"><Icon icon={Lock} /></span>} />
        <PasswordField
          ref={passwordRef}
          label={t('invite.newPassword')}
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
          label={t('invite.repeatPassword')}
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
          {busy ? t('invite.submitting') : t('invite.submit')}
          {busy ? null : <Icon icon={ArrowRight} directional />}
        </Button>
      </form>
      <p className="auth__note">
        {t('invite.expires', { date: formatDate(invitation.expires_at, lang, { dateStyle: 'long' }) })}
      </p>
    </>
  )
}

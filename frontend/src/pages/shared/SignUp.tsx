// S3 Physiotherapist sign-up (design/screens/shared/03-therapist-sign-up). Patients never sign up: they
// are invited. The API answers the same whether or not the e-mail already has an account.
import { ArrowRight, Lock, Mail, MailCheck } from 'lucide-react'
import type { FormEvent } from 'react'
import { useRef, useState } from 'react'
import { Trans, useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { api, ApiError } from '../../api/client'
import { Button } from '../../components/Button'
import { Checkbox } from '../../components/Checkbox'
import { Icon } from '../../components/Icon'
import { LegalLink } from '../../components/LegalLink'
import { Notice } from '../../components/Notice'
import { SegmentedControl } from '../../components/SegmentedControl'
import { PasswordField, TextField } from '../../components/TextField'
import type { Lang } from '../../i18n/config'
import { normaliseDigits } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { AuthLayout, AuthState } from './AuthLayout'
import { emailProblem, newPasswordProblem, requestError } from './authForm'

type Field = 'fullName' | 'email' | 'password' | 'terms'
type Errors = Partial<Record<Field | 'form', string>>

export function SignUp() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  usePageTitle(t('signUp.pageTitle'))

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [language, setLanguage] = useState<Lang>(lang)
  const [terms, setTerms] = useState(false)
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const [sentTo, setSentTo] = useState<string | null>(null)
  const nameRef = useRef<HTMLInputElement>(null)
  const emailRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)
  const termsRef = useRef<HTMLInputElement>(null)

  /** Shows the errors and puts the cursor in the first wrong field. True when there was one. */
  const showErrors = (found: Errors) => {
    setErrors(found)
    const order: [Field, typeof nameRef][] = [['fullName', nameRef], ['email', emailRef], ['password', passwordRef], ['terms', termsRef]]
    const first = order.find(([field]) => found[field])
    first?.[1].current?.focus()
    return Boolean(first)
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const emailKey = emailProblem(email)
    const passwordKey = newPasswordProblem(password)
    if (showErrors({
      fullName: fullName.trim() ? undefined : t('errors.required'),
      email: emailKey ? t(emailKey) : undefined,
      password: passwordKey ? t(passwordKey) : undefined,
      terms: terms ? undefined : t('errors.terms_not_accepted'),
    })) return

    setBusy(true)
    try {
      await api('/auth/therapist-signup', {
        method: 'POST',
        auth: false,
        body: { full_name: fullName.trim(), email: email.trim(), password, preferred_language: language, accept_terms: terms },
      })
      setSentTo(email.trim())
    } catch (e) {
      const code = e instanceof ApiError ? e.code : ''
      if (code === 'weak_password') showErrors({ password: t('errors.weak_password') })
      else if (code === 'terms_not_accepted') showErrors({ terms: t('errors.terms_not_accepted') })
      else setErrors({ form: requestError(e, t, (key) => i18n.exists(key)) })
    } finally {
      setBusy(false)
    }
  }

  if (sentTo) {
    return (
      <AuthLayout>
        <section className="auth__card card enter">
          <AuthState icon={<Icon icon={MailCheck} size={28} />} tone="good" title={t('signUp.sentTitle')}>
            <p>
              <Trans i18nKey="signUp.sentBody" values={{ email: sentTo }} components={{ email: <bdi dir="ltr" /> }} />
            </p>
            <p>{t('signUp.sentHelp')}</p>
            <Button variant="secondary" to={localeHref('/sign-in', lang)} state={{ role: 'therapist' }}>
              {t('common.backToSignIn')}
            </Button>
          </AuthState>
        </section>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout back={{ to: localeHref('/sign-in', lang), label: t('common.backToSignIn') }}>
      <section className="auth__card card enter" aria-labelledby="signup-title">
        <h1 id="signup-title" className="auth__title">
          {t('signUp.title')}
        </h1>
        <p className="auth__intro">{t('signUp.intro')}</p>

        <form className="auth__form" onSubmit={submit} noValidate>
          <TextField
            ref={nameRef}
            label={t('signUp.fullName')}
            name="full_name"
            autoComplete="name"
            maxLength={120}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            error={errors.fullName}
            required
          />
          <TextField
            ref={emailRef}
            label={t('signUp.email')}
            icon={Mail}
            type="email"
            name="email"
            dir="ltr"
            inputMode="email"
            autoComplete="email"
            autoCapitalize="none"
            spellCheck={false}
            value={email}
            onChange={(e) => setEmail(normaliseDigits(e.target.value))}
            error={errors.email}
            required
          />
          <PasswordField
            ref={passwordRef}
            label={t('signUp.password')}
            icon={Lock}
            name="new-password"
            autoComplete="new-password"
            hint={t('common.passwordHint')}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={errors.password}
            required
          />
          <div className="field">
            {/* seen label; screen readers get the same words from the radio group's legend */}
            <span className="field__label" aria-hidden="true">
              {t('signUp.language')}
            </span>
            <SegmentedControl
              legend={t('signUp.language')}
              name="preferred_language"
              value={language}
              onChange={setLanguage}
              options={[
                { value: 'en', label: t('lang.en') },
                { value: 'ar', label: t('lang.ar') },
              ]}
            />
          </div>
          <Checkbox
            ref={termsRef}
            label={<Trans i18nKey="signUp.terms" components={{ notice: <LegalLink /> }} />}
            checked={terms}
            onChange={(e) => setTerms(e.target.checked)}
            error={errors.terms}
          />
          {errors.form ? (
            <Notice tone="error" live>
              {errors.form}
            </Notice>
          ) : null}
          <Button type="submit" size="lg" block loading={busy}>
            {busy ? t('signUp.submitting') : t('signUp.submit')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
        </form>

        <p className="auth__alt">
          {t('signUp.haveAccount')}{' '}
          <Link to={localeHref('/sign-in', lang)} state={{ role: 'therapist' }}>
            {t('signUp.signIn')}
          </Link>
        </p>
        <Notice icon={Mail}>{t('signUp.emailNote')}</Notice>
      </section>
    </AuthLayout>
  )
}

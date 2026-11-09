// S5 Forgot password (design/screens/shared/05-forgot-password). The answer is the same whether or not an
// account exists, so the page never tells who has one.
import { ArrowLeft, ArrowRight, Mail } from 'lucide-react'
import type { FormEvent } from 'react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { api } from '../../api/client'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { TextField } from '../../components/TextField'
import { normaliseDigits } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { AuthLayout } from './AuthLayout'
import { emailProblem, requestError } from './authForm'

export function ForgotPassword() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  usePageTitle(t('forgot.pageTitle'))
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string>()
  const [formError, setFormError] = useState<string>()
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const emailRef = useRef<HTMLInputElement>(null)
  const signIn = localeHref('/sign-in', lang)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const key = emailProblem(email)
    setError(key ? t(key) : undefined)
    setFormError(undefined)
    if (key) return emailRef.current?.focus()
    setBusy(true)
    try {
      await api('/auth/forgot-password', { method: 'POST', auth: false, body: { email: email.trim() } })
      setSent(true)
    } catch (e) {
      setFormError(requestError(e, t, (k) => i18n.exists(k)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout back={{ to: signIn, label: t('common.backToSignIn') }}>
      <section className="auth__card card enter" aria-labelledby="forgot-title">
        <h1 id="forgot-title" className="auth__title">
          {t('forgot.title')}
        </h1>
        <p className="auth__intro">{t('forgot.intro')}</p>

        <form className="auth__form" onSubmit={submit} noValidate>
          <TextField
            ref={emailRef}
            label={t('forgot.email')}
            icon={Mail}
            type="email"
            name="email"
            dir="ltr"
            inputMode="email"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            value={email}
            onChange={(e) => {
              setEmail(normaliseDigits(e.target.value))
              setSent(false)
            }}
            error={error}
            required
          />
          <Button type="submit" size="lg" block loading={busy}>
            {t('forgot.submit')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
          {sent ? (
            <Notice tone="success" live>
              {t('forgot.sent')}
            </Notice>
          ) : null}
          {formError ? (
            <Notice tone="error" live>
              {formError}
            </Notice>
          ) : null}
        </form>

        <Link to={signIn} className="auth__link-back">
          <Icon icon={ArrowLeft} size={18} directional />
          {t('common.backToSignIn')}
        </Link>
      </section>
    </AuthLayout>
  )
}

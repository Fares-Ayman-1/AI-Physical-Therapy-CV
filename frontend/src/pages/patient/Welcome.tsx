// P1 Welcome and consent (design/screens/patient/01-welcome-consent): shown once, before the first exercise.
// How the app works, privacy, the language for voice and text, and the two consents.
import { useQueryClient } from '@tanstack/react-query'
import type { LucideIcon } from 'lucide-react'
import { ArrowRight, ClipboardCheck, Lock, Stethoscope, Video } from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { Trans, useTranslation } from 'react-i18next'
import { Navigate, useNavigate } from 'react-router-dom'

import { api } from '../../api/client'
import { giveConsent, useToday } from '../../api/patient'
import { useAuth } from '../../auth/context'
import { BrandMark } from '../../components/BrandMark'
import { Button } from '../../components/Button'
import { Checkbox } from '../../components/Checkbox'
import { Icon } from '../../components/Icon'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import { LegalLink } from '../../components/LegalLink'
import { Notice, PrivacyNote } from '../../components/Notice'
import type { Lang } from '../../i18n/config'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { requestError } from '../shared/authForm'
import { firstName } from './helpers'
import './patient.css'

const POINTS: { key: string; icon: LucideIcon }[] = [
  { key: 'camera', icon: Video },
  { key: 'privacy', icon: Lock },
  { key: 'supervision', icon: Stethoscope },
]

export function Welcome() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const today = useToday()
  usePageTitle(t('pages.welcome'))

  const [language, setLanguage] = useState<Lang>(lang)
  const [sharing, setSharing] = useState(false)
  const [notice, setNotice] = useState(false)
  const [errors, setErrors] = useState<{ sharing?: string; notice?: string; form?: string }>({})
  const [busy, setBusy] = useState(false)

  if (auth.status === 'signedIn' && !auth.user.needs_consent && !busy) {
    return <Navigate to={localeHref('/patient/today', lang)} replace />
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const found = {
      sharing: sharing ? undefined : t('patient.welcome.consentNeeded'),
      notice: notice ? undefined : t('patient.welcome.consentNeeded'),
    }
    setErrors(found)
    if (found.sharing || found.notice) return
    setBusy(true)
    try {
      const user = await giveConsent()
      if (language !== lang) await api('/me/settings', { method: 'PATCH', body: { preferred_language: language } })
      auth.updateUser(user)
      await queryClient.invalidateQueries({ queryKey: ['me'] })
      navigate(localeHref('/patient/today', language), { replace: true })
    } catch (e) {
      setErrors({ form: requestError(e, t, (key) => i18n.exists(key)) })
      setBusy(false)
    }
  }

  const name = auth.status === 'signedIn' ? firstName(auth.user.full_name) : ''
  const therapist = today.data?.therapist_name

  return (
    <div className="pt-page">
      <header className="pt-top">
        <BrandMark />
        <LanguageSwitch />
      </header>
      <main className="pt-narrow enter">
        <h1 className="pt-title">{t('patient.welcome.title', { name })}</h1>
        <p className="pt-lead">
          {therapist ? t('patient.welcome.intro', { therapist }) : t('patient.welcome.introPlain')}
        </p>

        <ul className="pt-points">
          {POINTS.map((p) => (
            <li key={p.key} className="pt-point card">
              <span className="pt-point__icon">
                <Icon icon={p.icon} />
              </span>
              <div>
                <h2>{t(`patient.welcome.${p.key}Title`)}</h2>
                <p>{t(`patient.welcome.${p.key}Body`)}</p>
              </div>
            </li>
          ))}
        </ul>

        <form className="pt-form" onSubmit={submit} noValidate>
          <fieldset className="pt-choice card">
            <legend className="pt-choice__legend">{t('patient.welcome.language')}</legend>
            <div className="pt-choice__options">
              {(['en', 'ar'] as const).map((l) => (
                <label key={l} className={`pt-radio${language === l ? ' is-checked' : ''}`} lang={l}>
                  <input type="radio" name="language" value={l} checked={language === l} onChange={() => setLanguage(l)} />
                  <span>{t(`lang.${l}`)}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="pt-consent card">
            <legend className="pt-consent__legend">
              <Icon icon={ClipboardCheck} size={18} />
              {t('patient.welcome.consentTitle')}
            </legend>
            <Checkbox label={t('patient.welcome.consentSharing')} checked={sharing} onChange={(e) => setSharing(e.target.checked)} error={errors.sharing} />
            <Checkbox label={<Trans i18nKey="patient.welcome.consentNotice" components={{ notice: <LegalLink /> }} />} checked={notice} onChange={(e) => setNotice(e.target.checked)} error={errors.notice} />
          </fieldset>

          {errors.form ? (
            <Notice tone="error" live>
              {errors.form}
            </Notice>
          ) : null}
          <Button type="submit" size="lg" block loading={busy}>
            {t('patient.welcome.continue')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
        </form>
        <PrivacyNote />
      </main>
    </div>
  )
}

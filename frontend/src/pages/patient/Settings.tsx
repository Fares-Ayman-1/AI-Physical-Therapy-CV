// P9 Settings (design/screens/patient/09-settings): language, voice, voice speed, text size, what is
// shared, sign out. Each change is saved at once. Reminders and data download are not in this version
// (SPEC.md), so they are not shown.
import { ChevronDown, LogOut, Stethoscope } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import type { Settings as SettingsData } from '../../api/patient'
import { useSettings, useToday, useUpdateSettings } from '../../api/patient'
import { useAuth } from '../../auth/context'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice, PrivacyNote } from '../../components/Notice'
import { SegmentedControl } from '../../components/SegmentedControl'
import type { Lang } from '../../i18n/config'
import { localeHref, switchLangHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { initials } from '../../layouts/initials'
import { canSpeak, speak } from '../../live/voice'
import { QueryView } from './common'
import './patient.css'

export function Settings() {
  const { t } = useTranslation()
  const settings = useSettings()
  usePageTitle(t('pages.settings'))
  return <QueryView query={settings}>{(data) => <SettingsView data={data} />}</QueryView>
}

function SettingsView({ data }: { data: SettingsData }) {
  const { t } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const today = useToday()
  const update = useUpdateSettings()
  const [saved, setSaved] = useState(false)
  const user = auth.status === 'signedIn' ? auth.user : null

  const change = (patch: Partial<SettingsData>) => {
    setSaved(false)
    update.mutate(patch, { onSuccess: () => setSaved(true) })
  }

  const changeLanguage = (next: Lang) => {
    update.mutate({ preferred_language: next }, { onSuccess: () => navigate(switchLangHref(location.pathname, location.search, next)) })
  }

  const signOut = async () => {
    await auth.signOut()
    navigate(localeHref('/sign-in', lang), { replace: true })
  }

  return (
    <div className="pt-settings enter">
      <header>
        <h1 className="pt-title">{t('pages.settings')}</h1>
        <p className="pt-lead">{t('patient.settings.intro')}</p>
      </header>

      <section className="pt-profile card">
        <div className="pt-profile__row">
          <span className="avatar avatar--lg" aria-hidden="true">
            {initials(user?.full_name ?? '')}
          </span>
          <div>
            <p className="pt-profile__name">
              <bdi>{user?.full_name}</bdi>
            </p>
            <p className="pt-muted">
              <bdi dir="ltr">{user?.email}</bdi>
            </p>
          </div>
        </div>
        {today.data ? (
          <p className="pt-profile__therapist">
            <Icon icon={Stethoscope} size={18} />
            <span>
              {t('patient.settings.therapist')} <bdi className="pt-strong">{today.data.therapist_name}</bdi>
            </span>
          </p>
        ) : null}
      </section>

      <section className="pt-prefs card" aria-labelledby="prefs-title">
        <h2 id="prefs-title" className="pt-kicker">{t('patient.settings.preferences')}</h2>

        <div className="pt-pref">
          <div>
            <p className="pt-pref__label" aria-hidden="true">{t('lang.label')}</p>
            <p className="pt-muted">{t('patient.settings.languageHint')}</p>
          </div>
          <SegmentedControl
            legend={t('lang.label')}
            name="language"
            value={lang}
            onChange={changeLanguage}
            options={[
              { value: 'en', label: t('lang.en') },
              { value: 'ar', label: t('lang.ar') },
            ]}
          />
        </div>

        <div className="pt-pref pt-pref--row">
          <label className="pt-pref__label" htmlFor="voice-switch">
            {t('patient.settings.voice')}
            <span className="pt-muted">{canSpeak() ? t('patient.settings.voiceHint') : t('patient.settings.voiceMissing')}</span>
          </label>
          <input
            id="voice-switch"
            type="checkbox"
            role="switch"
            className="pt-switch"
            checked={data.voice_enabled}
            onChange={(e) => change({ voice_enabled: e.target.checked })}
          />
        </div>

        <div className="pt-pref">
          <p className="pt-pref__label" aria-hidden="true">{t('patient.settings.speed')}</p>
          <SegmentedControl
            legend={t('patient.settings.speed')}
            name="voice_speed"
            value={data.voice_speed}
            onChange={(v) => {
              change({ voice_speed: v })
              if (data.voice_enabled) speak(t('patient.settings.speedSample'), lang, v)
            }}
            options={(['slow', 'normal', 'fast'] as const).map((v) => ({ value: v, label: t(`patient.settings.speed_${v}`) }))}
          />
        </div>

        <div className="pt-pref">
          <p className="pt-pref__label" aria-hidden="true">{t('patient.settings.textSize')}</p>
          <SegmentedControl
            legend={t('patient.settings.textSize')}
            name="text_size"
            value={data.text_size}
            onChange={(v) => change({ text_size: v })}
            options={(['normal', 'large', 'extra_large'] as const).map((v) => ({ value: v, label: t(`patient.settings.size_${v}`) }))}
          />
        </div>
        <p className="pt-saved" role="status">
          {update.isError ? t('patient.settings.saveFailed') : saved ? t('patient.settings.saved') : ''}
        </p>
      </section>

      <section className="pt-block card" aria-labelledby="privacy-title">
        <h2 id="privacy-title" className="pt-kicker">{t('patient.settings.privacy')}</h2>
        <PrivacyNote />
        <details className="pt-details">
          <summary>
            {t('patient.settings.sharedTitle')}
            <Icon icon={ChevronDown} size={18} />
          </summary>
          <ul>
            {['angles', 'reps', 'mistakes', 'pain', 'notes'].map((k) => (
              <li key={k}>{t(`patient.settings.shared_${k}`)}</li>
            ))}
          </ul>
          <p className="pt-muted">{t('patient.settings.notShared')}</p>
        </details>
        <Link className="legal__link" to={localeHref('/privacy', lang)}>
          {t('patient.settings.readNotice')}
        </Link>
      </section>

      {update.isError ? <Notice tone="error">{t('patient.settings.saveFailed')}</Notice> : null}

      <Button variant="secondary" className="pt-signout" onClick={signOut}>
        <Icon icon={LogOut} size={18} directional />
        {t('nav.signOut')}
      </Button>
      <p className="pt-muted pt-center">{t('app.disclaimer')}</p>
    </div>
  )
}

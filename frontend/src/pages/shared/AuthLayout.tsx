// The frame of the account pages (S2-S6 and the e-mail confirmation): on desktop a navy story panel at the
// start, on phones only the top bar; the page's card goes in the middle.
import { ArrowLeft, Lock } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { BrandMark } from '../../components/BrandMark'
import { Icon } from '../../components/Icon'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import { PrivacyNote } from '../../components/Notice'
import { formatNumber } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import './auth.css'

type Props = {
  children: ReactNode
  /** A back arrow in the top bar (phones), e.g. to sign-in. */
  back?: { to: string; label: string }
}

export function AuthLayout({ children, back }: Props) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = t('units.degrees', { value: formatNumber(110, lang) })

  return (
    <div className="auth">
      <aside className="auth__story">
        <BrandMark to={localeHref('/', lang)} onDark />
        <div className="auth__story-body">
          <span className="auth__pill">{t('signIn.heroPill')}</span>
          <h2 className="auth__headline">{t('signIn.heroTitle')}</h2>
          <p className="auth__lead">{t('signIn.heroBody')}</p>
          <KneeFigure label={t('signIn.heroTarget', { angle })} />
        </div>
        <p className="auth__story-privacy">
          <Icon icon={Lock} size={16} />
          <span>{t('privacy.long')}</span>
        </p>
      </aside>

      <div className="auth__main">
        <header className="auth__top">
          {back ? (
            <Link to={back.to} className="auth__back">
              <Icon icon={ArrowLeft} directional />
              <span className="sr-only">{back.label}</span>
            </Link>
          ) : null}
          <span className="auth__top-brand">
            <BrandMark to={localeHref('/', lang)} />
          </span>
          <LanguageSwitch />
        </header>

        <main className="auth__center">{children}</main>

        <footer className="auth__footer">
          <span className="auth__footer-privacy">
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
    <figure className="auth__figure">
      <span className="auth__target">{label}</span>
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

/** A result shown in place of a form: an icon, a title, a few words and an action. */
export function AuthState({ icon, tone = 'info', title, children }: {
  icon: ReactNode
  tone?: 'info' | 'good' | 'error'
  title: string
  children: ReactNode
}) {
  return (
    <div className="auth__state" role={tone === 'error' ? 'alert' : 'status'}>
      <span className={`auth__state-icon auth__state-icon--${tone}`}>{icon}</span>
      <h1 className="auth__title">{title}</h1>
      {children}
    </div>
  )
}

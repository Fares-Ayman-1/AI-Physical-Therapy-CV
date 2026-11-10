// S1 Landing page (design/screens/shared/01-landing): what the app does, how it works, the two portals,
// privacy. The start page at /en and /ar. Only the hero moves (one 3D scene, see HeroStage).
import type { LucideIcon } from 'lucide-react'
import { ArrowRight, Check, ChartLine, Eye, GraduationCap, Info, ListOrdered, Lock, ShieldCheck, Speech, Stethoscope, User } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { useAuth } from '../../auth/context'
import { homePath } from '../../auth/homePath'
import { BrandMark } from '../../components/BrandMark'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import { formatNumber } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { HeroStage } from './HeroStage'
import './landing.css'

const STEPS: { key: string; icon: LucideIcon }[] = [
  { key: 'watches', icon: Eye },
  { key: 'counts', icon: ListOrdered },
  { key: 'corrects', icon: Speech },
  { key: 'reports', icon: ChartLine },
]

const PATIENT_ITEMS = ['plan', 'coaching', 'pain', 'progress']
const THERAPIST_ITEMS = ['builder', 'dashboard', 'history', 'alerts']
const PRIVACY_POINTS = ['noVideo', 'onDevice', 'numbersOnly']

export function Landing() {
  const { t } = useTranslation()
  const lang = useLang()
  const auth = useAuth()
  usePageTitle(t('landing.pageTitle'))

  const signedIn = auth.status === 'signedIn'
  const entry = signedIn ? localeHref(homePath(auth.user), lang) : localeHref('/sign-in', lang)
  const entryLabel = signedIn ? t('landing.openApp') : t('landing.signIn')

  return (
    <div className="landing">
      <a className="skip-link" href="#main">
        {t('app.skipToContent')}
      </a>
      <header className="landing__top">
        <div className="landing__bar">
          <span className="landing__brand">
            <BrandMark to={localeHref('/', lang)} />
          </span>
          <nav className="landing__nav" aria-label={t('nav.main')}>
            <a href="#how">{t('landing.nav.how')}</a>
            <a href="#patients">{t('landing.nav.patients')}</a>
            <a href="#therapists">{t('landing.nav.therapists')}</a>
            <a href="#privacy">{t('landing.nav.privacy')}</a>
          </nav>
          <div className="landing__actions">
            <LanguageSwitch />
            <Button to={entry} className="landing__signin">
              {entryLabel}
            </Button>
          </div>
        </div>
      </header>

      <main id="main">
        <section className="landing__hero" aria-labelledby="hero-title">
          <div className="landing__hero-text">
            <span className="landing__pill">
              <span className="landing__pill-dot" />
              {t('landing.hero.pill')}
            </span>
            <h1 id="hero-title" className="landing__title">
              {t('landing.hero.title')}
            </h1>
            <p className="landing__lead">{t('landing.hero.lead')}</p>
            <div className="landing__cta">
              <Button to={entry} size="lg">
                {entryLabel}
                <Icon icon={ArrowRight} directional />
              </Button>
              <a className="btn btn--secondary btn--lg" href="#how">
                {t('landing.hero.how')}
              </a>
            </div>
            <p className="landing__note">
              <span className="landing__note-icon">
                <Icon icon={ShieldCheck} size={18} />
              </span>
              {t('landing.hero.note')}
            </p>
          </div>
          <HeroStage />
        </section>

        <section id="how" className="landing__section" aria-labelledby="how-title">
          <header className="landing__head">
            <span className="landing__kicker">{t('landing.how.pill')}</span>
            <h2 id="how-title">{t('landing.how.title')}</h2>
            <p>{t('landing.how.intro')}</p>
          </header>
          <ol className="landing__steps">
            {STEPS.map((step, i) => (
              <li key={step.key} className="landing__step card">
                <div className="landing__step-top">
                  <span className="landing__icon">
                    <Icon icon={step.icon} />
                  </span>
                  <span className="landing__step-no" aria-hidden="true">
                    {formatNumber(i + 1, lang, { minimumIntegerDigits: 2 })}
                  </span>
                </div>
                <h3>{t(`landing.how.${step.key}.title`)}</h3>
                <p>{t(`landing.how.${step.key}.body`)}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="landing__section landing__section--tint" aria-labelledby="portals-title">
          <header className="landing__head">
            <span className="landing__kicker">{t('landing.portals.pill')}</span>
            <h2 id="portals-title">{t('landing.portals.title')}</h2>
            <p>{t('landing.portals.intro')}</p>
          </header>
          <div className="landing__portals">
            <Portal
              id="patients"
              icon={User}
              who="patients"
              items={PATIENT_ITEMS}
              footer={
                <p className="landing__portal-foot">
                  <Icon icon={Info} size={16} />
                  {t('landing.portals.patients.foot')}
                </p>
              }
            />
            <Portal
              id="therapists"
              icon={Stethoscope}
              who="therapists"
              items={THERAPIST_ITEMS}
              footer={
                <Link className="landing__portal-foot landing__portal-link" to={localeHref('/sign-up', lang)}>
                  {t('landing.portals.therapists.foot')}
                  <Icon icon={ArrowRight} size={16} directional />
                </Link>
              }
            />
          </div>
        </section>

        <section id="privacy" className="landing__privacy" aria-labelledby="privacy-title">
          <span className="landing__privacy-icon">
            <Icon icon={Lock} size={26} />
          </span>
          <h2 id="privacy-title" className="landing__kicker landing__kicker--on-dark">
            {t('landing.privacy.pill')}
          </h2>
          <p className="landing__quote">{t('landing.privacy.quote')}</p>
          <ul className="landing__points">
            {PRIVACY_POINTS.map((key) => (
              <li key={key}>{t(`landing.privacy.${key}`)}</li>
            ))}
          </ul>
        </section>
      </main>

      <footer className="landing__footer">
        <div className="landing__footer-brand">
          <BrandMark wordmark={false} />
          <div>
            <p className="landing__footer-name" lang="en" dir="ltr">
              {t('app.name')}
            </p>
            <p>{t('landing.footer.tagline')}</p>
            <Link className="landing__footer-link" to={localeHref('/privacy', lang)}>
              {t('landing.footer.legal')}
            </Link>
          </div>
        </div>
        <span className="landing__badge">
          <Icon icon={GraduationCap} size={16} />
          {t('landing.footer.project')}
        </span>
      </footer>
    </div>
  )
}

function Portal({ id, icon, who, items, footer }: {
  id: string
  icon: LucideIcon
  who: 'patients' | 'therapists'
  items: string[]
  footer: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <article id={id} className="landing__portal card" aria-labelledby={`${id}-title`}>
      <div className="landing__portal-top">
        <span className="landing__icon landing__icon--tint">
          <Icon icon={icon} />
        </span>
        <span className="landing__chip">{t(`landing.portals.${who}.chip`)}</span>
      </div>
      <h3 id={`${id}-title`}>{t(`landing.portals.${who}.title`)}</h3>
      <p className="landing__portal-intro">{t(`landing.portals.${who}.intro`)}</p>
      <ul className="landing__list">
        {items.map((item) => (
          <li key={item}>
            <span className="landing__tick">
              <Icon icon={Check} size={14} />
            </span>
            <span>
              <strong>{t(`landing.portals.${who}.${item}.label`)}</strong> {t(`landing.portals.${who}.${item}.text`)}
            </span>
          </li>
        ))}
      </ul>
      {footer}
    </article>
  )
}

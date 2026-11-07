// Patient portal frame (DESIGN.md "Navigation"): phone = top bar + bottom tabs Today · Progress · Settings;
// desktop = the same three items in the top bar. The live session (later) opens without this frame.
import type { LucideIcon } from 'lucide-react'
import { CalendarDays, ChartLine, Settings } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { NavLink, Outlet } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { BrandMark } from '../components/BrandMark'
import { Icon } from '../components/Icon'
import { LanguageSwitch } from '../components/LanguageSwitch'
import { localeHref } from '../i18n/href'
import { useLang } from '../i18n/useLang'
import { initials } from './initials'
import './patient-layout.css'

const YEAR = new Date().getFullYear()

const ITEMS: { path: string; key: string; icon: LucideIcon }[] = [
  { path: '/patient/today', key: 'nav.today', icon: CalendarDays },
  { path: '/patient/progress', key: 'nav.progress', icon: ChartLine },
  { path: '/patient/settings', key: 'nav.settings', icon: Settings },
]

export function PatientLayout() {
  const { t } = useTranslation()
  const lang = useLang()
  const { user } = useAuth()
  const name = user?.full_name ?? ''

  return (
    <div className="p-shell">
      <a className="skip-link" href="#main">
        {t('app.skipToContent')}
      </a>
      <header className="p-topbar">
        <BrandMark to={localeHref('/patient/today', lang)} />
        <nav className="p-topnav" aria-label={t('nav.main')}>
          {ITEMS.map((item) => (
            <NavLink key={item.path} to={localeHref(item.path, lang)} className="p-topnav__link">
              {t(item.key)}
            </NavLink>
          ))}
        </nav>
        <div className="p-topbar__end">
          <LanguageSwitch />
          <div className="p-user">
            <span className="avatar" aria-hidden="true">
              {initials(name)}
            </span>
            <span className="p-user__text">
              <bdi className="p-user__name">{name}</bdi>
              <span className="p-user__role">{t('app.patientPortal')}</span>
            </span>
          </div>
        </div>
      </header>

      <main id="main" className="p-main" tabIndex={-1}>
        <Outlet />
      </main>

      <footer className="p-footer">
        <span>{t('app.copyright', { year: YEAR })}</span>
        <span>{t('app.disclaimer')}</span>
      </footer>

      <nav className="p-tabbar" aria-label={t('nav.main')}>
        {ITEMS.map((item) => (
          <NavLink key={item.path} to={localeHref(item.path, lang)} className="p-tabbar__link">
            <Icon icon={item.icon} size={24} />
            <span>{t(item.key)}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  )
}

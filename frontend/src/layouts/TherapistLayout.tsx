// Physiotherapist portal frame (DESIGN.md "Navigation"): desktop = navy sidebar Dashboard · Patients ·
// Alerts (with the open-alert count) and the name at the bottom; tablet = icon rail; phone = navy top bar,
// a menu sheet and bottom tabs.
import { useQuery } from '@tanstack/react-query'
import type { LucideIcon } from 'lucide-react'
import { Bell, LayoutGrid, LogOut, Menu, Search, Users, X } from 'lucide-react'
import type { FormEvent } from 'react'
import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { api } from '../api/client'
import type { Page } from '../api/types'
import { useAuth } from '../auth/context'
import { BrandMark } from '../components/BrandMark'
import { Icon } from '../components/Icon'
import { LanguageSwitch } from '../components/LanguageSwitch'
import { formatNumber } from '../i18n/format'
import { localeHref } from '../i18n/href'
import { useLang } from '../i18n/useLang'
import { initials } from './initials'
import './therapist-layout.css'

const ITEMS: { path: string; key: string; icon: LucideIcon; badge?: boolean }[] = [
  { path: '/therapist/dashboard', key: 'nav.dashboard', icon: LayoutGrid },
  { path: '/therapist/patients', key: 'nav.patients', icon: Users },
  { path: '/therapist/alerts', key: 'nav.alerts', icon: Bell, badge: true },
]

function useOpenAlerts() {
  return useQuery({
    queryKey: ['alerts', 'open-count'],
    queryFn: () => api<Page<unknown>>('/alerts?status=open&limit=1').then((page) => page.pagination.total),
    refetchInterval: 60_000,
  })
}

function AlertBadge({ count }: { count: number | undefined }) {
  const { t } = useTranslation()
  const lang = useLang()
  if (!count) return null
  return (
    <>
      <span className="badge" aria-hidden="true">
        {formatNumber(count, lang)}
      </span>
      <span className="sr-only">{t('nav.openAlerts', { count })}</span>
    </>
  )
}

export function TherapistLayout() {
  const { t } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const { user, signOut } = useAuth()
  const { data: openAlerts } = useOpenAlerts()
  const menu = useRef<HTMLDialogElement>(null)
  const { pathname } = useLocation()
  const name = user?.full_name ?? ''

  // The phone menu closes when one of its links opens a page.
  useEffect(() => {
    menu.current?.close()
  }, [pathname])

  function closeMenu() {
    menu.current?.close()
  }

  const out = async () => {
    closeMenu()
    await signOut()
    navigate(localeHref('/sign-in', lang), { replace: true })
  }

  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const q = new FormData(event.currentTarget).get('search')?.toString().trim() ?? ''
    navigate(localeHref(`/therapist/patients${q ? `?search=${encodeURIComponent(q)}` : ''}`, lang))
  }

  const links = (className: string) =>
    ITEMS.map((item) => (
      <NavLink key={item.path} to={localeHref(item.path, lang)} className={className}>
        <span className="t-nav__icon">
          <Icon icon={item.icon} size={22} />
          {item.badge ? <AlertBadge count={openAlerts} /> : null}
        </span>
        <span className="t-nav__label">{t(item.key)}</span>
      </NavLink>
    ))

  return (
    <div className="t-shell">
      <a className="skip-link" href="#main">
        {t('app.skipToContent')}
      </a>

      <aside className="t-sidebar">
        <div className="t-sidebar__brand">
          <BrandMark to={localeHref('/therapist/dashboard', lang)} onDark />
          <span className="t-sidebar__portal">{t('app.clinicalPortal')}</span>
        </div>
        <nav className="t-nav" aria-label={t('nav.main')}>
          {links('t-nav__link')}
        </nav>
        <div className="t-sidebar__user">
          <span className="avatar avatar--on-dark" aria-hidden="true">
            {initials(name)}
          </span>
          <bdi className="t-sidebar__name">{name}</bdi>
          <button type="button" className="t-signout" onClick={out}>
            <Icon icon={LogOut} size={18} directional />
            <span className="t-nav__label">{t('nav.signOut')}</span>
          </button>
        </div>
      </aside>

      <div className="t-body">
        <header className="t-topbar">
          <button type="button" className="t-iconbtn t-menu-btn" onClick={() => menu.current?.showModal()} aria-label={t('nav.openMenu')}>
            <Icon icon={Menu} size={24} />
          </button>
          <span className="t-topbar__brand">
            <BrandMark to={localeHref('/therapist/dashboard', lang)} onDark />
          </span>
          <form className="t-search" role="search" onSubmit={search}>
            <Icon icon={Search} className="t-search__icon" />
            <label className="sr-only" htmlFor="t-search">
              {t('search.patients')}
            </label>
            <input id="t-search" name="search" type="search" className="t-search__input" placeholder={t('search.placeholder')} />
          </form>
          <div className="t-topbar__end">
            <LanguageSwitch />
            <NavLink to={localeHref('/therapist/alerts', lang)} className="t-iconbtn t-bell">
              <span className="t-nav__icon">
                <Icon icon={Bell} size={22} />
                <AlertBadge count={openAlerts} />
              </span>
              <span className="sr-only">{t('nav.alerts')}</span>
            </NavLink>
          </div>
        </header>

        <main id="main" className="t-main" tabIndex={-1}>
          <Outlet />
        </main>
      </div>

      <nav className="t-tabbar" aria-label={t('nav.main')}>
        {links('t-tabbar__link')}
      </nav>

      <dialog ref={menu} className="t-menu" aria-label={t('nav.main')} onClick={(e) => e.target === e.currentTarget && e.currentTarget.close()}>
        <div className="t-menu__panel">
          <div className="t-menu__head">
            <BrandMark onDark />
            <button type="button" className="t-iconbtn" onClick={closeMenu} aria-label={t('nav.closeMenu')}>
              <Icon icon={X} size={24} />
            </button>
          </div>
          <nav className="t-nav" aria-label={t('nav.main')}>
            {links('t-nav__link')}
          </nav>
          <div className="t-sidebar__user">
            <span className="avatar avatar--on-dark" aria-hidden="true">
              {initials(name)}
            </span>
            <bdi className="t-sidebar__name">{name}</bdi>
          </div>
          <LanguageSwitch onDark />
          <button type="button" className="t-signout t-signout--wide" onClick={out}>
            <Icon icon={LogOut} size={18} directional />
            <span>{t('nav.signOut')}</span>
          </button>
        </div>
      </dialog>
    </div>
  )
}

// "EN | ع": real links to the same page in the other language (crawlable, work without JavaScript state).
// The choice is saved in a cookie by LangLayout when the new page opens.
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'

import type { Lang } from '../i18n/config'
import { LANGS } from '../i18n/config'
import { switchLangHref } from '../i18n/href'
import { useLang } from '../i18n/useLang'

// Each language is named in itself, so these are the same on every page.
const SHORT: Record<Lang, string> = { en: 'EN', ar: 'ع' }

export function LanguageSwitch({ onDark = false }: { onDark?: boolean }) {
  const { t } = useTranslation()
  const current = useLang()
  const location = useLocation()

  return (
    <nav className={`lang-switch${onDark ? ' lang-switch--on-dark' : ''}`} aria-label={t('lang.label')}>
      {LANGS.map((lang) => (
        <Link
          key={lang}
          className="lang-switch__link"
          to={switchLangHref(location.pathname, location.search, lang)}
          hrefLang={lang}
          lang={lang}
          aria-current={lang === current ? 'true' : undefined}
          aria-label={t('lang.switchTo', { language: t(`lang.${lang}`) })}
          state={location.state}
        >
          {SHORT[lang]}
        </Link>
      ))}
    </nav>
  )
}

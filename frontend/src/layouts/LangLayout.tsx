// Every page lives under /en or /ar. This layout checks the prefix, loads that language's messages, saves
// the choice for the next visit, and keeps <html lang dir> in step (see i18n.ts).
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, useLocation, useParams } from 'react-router-dom'

import type { Lang } from '../i18n/config'
import { isLang, preferredLang, saveLang } from '../i18n/config'
import { localeHref } from '../i18n/href'

export function LangLayout() {
  const { lang } = useParams()
  const location = useLocation()
  if (!isLang(lang)) {
    // "/sign-in" or "/xx/page": keep the path, add the visitor's language.
    return <Navigate to={localeHref(location.pathname + location.search, preferredLang())} replace />
  }
  return <LangScope lang={lang} />
}

function LangScope({ lang }: { lang: Lang }) {
  const { i18n } = useTranslation()
  useEffect(() => {
    saveLang(lang)
    if (i18n.language !== lang) void i18n.changeLanguage(lang)
  }, [lang, i18n])
  return <Outlet />
}

/** "/" in development (the server does the same redirect in production). */
export function RootRedirect() {
  return <Navigate to={localeHref('/', preferredLang())} replace />
}

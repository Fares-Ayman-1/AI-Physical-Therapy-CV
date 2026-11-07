// Every internal link goes through localeHref, so the language prefix is never lost or hand-built.
import type { Lang } from './config'
import { isLang } from './config'

/** localeHref('/sign-in', 'ar') gives '/ar/sign-in'; localeHref('/', 'en') gives '/en'. */
export function localeHref(path: string, lang: Lang): string {
  const clean = path.startsWith('/') ? path : `/${path}`
  return clean === '/' ? `/${lang}` : `/${lang}${clean}`
}

/** The same page in another language: '/en/patient/today?x=1' becomes '/ar/patient/today?x=1'. */
export function switchLangHref(pathname: string, search: string, lang: Lang): string {
  const parts = pathname.split('/')
  const rest = isLang(parts[1]) ? `/${parts.slice(2).join('/')}` : pathname
  return `${localeHref(rest === '/' ? '/' : rest.replace(/\/$/, ''), lang)}${search}`
}

/** A path without its language prefix: '/ar/patient/today' gives '/patient/today'. */
export function stripLang(pathname: string): string {
  const parts = pathname.split('/')
  return isLang(parts[1]) ? `/${parts.slice(2).join('/')}` : pathname
}

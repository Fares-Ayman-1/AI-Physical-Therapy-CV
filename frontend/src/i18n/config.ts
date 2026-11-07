// The two languages of the app. A language is part of the URL (/en/..., /ar/...), never a hidden setting.

export const LANGS = ['en', 'ar'] as const
export type Lang = (typeof LANGS)[number]
export const DEFAULT_LANG: Lang = 'en'

/** Cookie that remembers the visitor's last language, read by the server when it redirects "/". */
export const LANG_COOKIE = 'lang'

export function isLang(value: unknown): value is Lang {
  return typeof value === 'string' && (LANGS as readonly string[]).includes(value)
}

export function dirOf(lang: Lang): 'ltr' | 'rtl' {
  return lang === 'ar' ? 'rtl' : 'ltr'
}

/** The language at the start of a path ("/ar/sign-in" gives "ar"), or null. */
export function langFromPath(pathname: string): Lang | null {
  const first = pathname.split('/')[1]
  return isLang(first) ? first : null
}

export function savedLang(cookie: string = typeof document === 'undefined' ? '' : document.cookie): Lang | null {
  const value = cookie
    .split(';')
    .map((part) => part.trim().split('='))
    .find(([name]) => name === LANG_COOKIE)?.[1]
  return isLang(value) ? value : null
}

export function saveLang(lang: Lang): void {
  document.cookie = `${LANG_COOKIE}=${lang}; Path=/; Max-Age=31536000; SameSite=Lax`
}

/** Where "/" sends a visitor: the saved choice, then an Arabic browser, then English. Same order as the server. */
export function preferredLang(
  cookie?: string,
  browserLangs: readonly string[] = typeof navigator === 'undefined' ? [] : navigator.languages,
): Lang {
  const saved = savedLang(cookie)
  if (saved) return saved
  for (const tag of browserLangs) {
    const base = tag.toLowerCase().split('-')[0]
    if (isLang(base)) return base
  }
  return DEFAULT_LANG
}

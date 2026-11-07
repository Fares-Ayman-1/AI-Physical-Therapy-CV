// i18next setup. Each language file is its own chunk: Arabic visitors never download the English strings.
// There is no fallback language; the key-parity test (i18n.test.ts) keeps both files complete.
import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import type { Lang } from './config'
import { dirOf } from './config'

const loaders: Record<Lang, () => Promise<{ default: Record<string, unknown> }>> = {
  en: () => import('./locales/en.json'),
  ar: () => import('./locales/ar.json'),
}

function applyToDocument(lang: Lang) {
  document.documentElement.lang = lang
  document.documentElement.dir = dirOf(lang)
}

export async function setupI18n(lang: Lang) {
  i18n.on('languageChanged', (l) => applyToDocument(l as Lang))
  await i18n
    .use({
      type: 'backend',
      read(language: string, _ns: string, callback: (err: unknown, data: unknown) => void) {
        const load = loaders[language as Lang]
        if (!load) return callback(new Error(`unknown language ${language}`), false)
        load().then((m) => callback(null, m.default), (e) => callback(e, false))
      },
    })
    .use(initReactI18next)
    .init({
      lng: lang,
      supportedLngs: ['en', 'ar'],
      fallbackLng: false,
      load: 'currentOnly',
      interpolation: { escapeValue: false }, // React escapes already
      react: { useSuspense: false },
      saveMissing: true,
      missingKeyHandler: (lngs, _ns, key) => {
        // Loud in development; in production it is a logged event and the key is shown.
        const message = `i18n.missing_key ${lngs.join(',')} ${key}`
        if (import.meta.env.DEV) console.error(message)
        else console.warn(message)
      },
    })
  applyToDocument(lang)
  return i18n
}

export default i18n

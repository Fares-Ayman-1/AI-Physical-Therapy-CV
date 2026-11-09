import i18next from 'i18next'
import { describe, expect, it } from 'vitest'

import { preferredLang, savedLang } from './config'
import { formatPercent, normaliseDigits } from './format'
import { localeHref, stripLang, switchLangHref } from './href'
import ar from './locales/ar.json'
import en from './locales/en.json'

const PLURAL = /_(zero|one|two|few|many|other)$/

function keys(obj: object, prefix = ''): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    v && typeof v === 'object' ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`])
}

describe('message files', () => {
  it('have the same keys in English and Arabic (plural forms aside)', () => {
    const base = (lang: object) => [...new Set(keys(lang).map((k) => k.replace(PLURAL, '')))].sort()
    expect(base(ar)).toEqual(base(en))
  })

  it('have every plural form each language needs', () => {
    for (const [lang, messages] of [['en', en], ['ar', ar]] as const) {
      const all = keys(messages)
      const plurals = new Set(all.filter((k) => PLURAL.test(k)).map((k) => k.replace(PLURAL, '')))
      const needed = new Intl.PluralRules(lang).resolvedOptions().pluralCategories
      for (const key of plurals) for (const form of needed) expect(all, `${lang} ${key}_${form}`).toContain(`${key}_${form}`)
    }
  })

  it('are the only source of UI text: no literals in components, every t() key exists', () => {
    const files = import.meta.glob(['../**/*.tsx', '!../**/*.test.tsx'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>
    expect(Object.keys(files).length).toBeGreaterThan(10)
    const all = new Set(keys(en).map((k) => k.replace(PLURAL, '')))
    const missing: string[] = []
    const literals: string[] = []
    for (const [file, code] of Object.entries(files)) {
      for (const m of code.matchAll(/\bt\(\s*'([\w.]+)'|i18nKey="([\w.]+)"|Key: '([\w.]+)'/g)) {
        const key = m[1] ?? m[2] ?? m[3]
        if (!all.has(key)) missing.push(`${file}: ${key}`)
      }
      // text between JSX tags, or a literal in a text attribute
      for (const m of code.matchAll(/>\s*([A-Za-z\u0600-\u06FF][^<>{}\n]*?)\s*<\/|\b(?:aria-label|placeholder|title|alt)="([^"]+)"/g))
        literals.push(`${file}: ${m[1] ?? m[2]}`)
    }
    expect(missing).toEqual([])
    expect(literals).toEqual([])
  })
})

describe('Arabic plurals', () => {
  it('use all six forms', async () => {
    const i18n = i18next.createInstance()
    await i18n.init({ lng: 'ar', resources: { ar: { translation: ar } } })
    const say = (count: number) => i18n.t('nav.openAlerts', { count })
    expect(say(0)).toBe('لا توجد تنبيهات مفتوحة')
    expect(say(1)).toBe('تنبيه مفتوح واحد')
    expect(say(2)).toBe('تنبيهان مفتوحان')
    expect(say(3)).toBe('3 تنبيهات مفتوحة')
    expect(say(11)).toBe('11 تنبيهًا مفتوحًا')
    expect(say(100)).toBe('100 تنبيه مفتوح')
  })
})

describe('numbers with units in Arabic text', () => {
  it('keep the degree sign after the number (isolated left to right)', async () => {
    const i18n = i18next.createInstance()
    await i18n.init({ lng: 'ar', resources: { ar: { translation: ar } } })
    expect(i18n.t('units.degrees', { value: 110 })).toBe('⁦110°⁩')
  })
})

describe('links keep the language', () => {
  it('builds prefixed links', () => {
    expect(localeHref('/sign-in', 'ar')).toBe('/ar/sign-in')
    expect(localeHref('/', 'en')).toBe('/en')
    expect(localeHref('patient/today', 'en')).toBe('/en/patient/today')
  })

  it('switches the language of the same page', () => {
    expect(switchLangHref('/en/patient/today', '?week=2', 'ar')).toBe('/ar/patient/today?week=2')
    expect(switchLangHref('/ar', '', 'en')).toBe('/en')
    expect(switchLangHref('/ar/', '', 'en')).toBe('/en')
    expect(stripLang('/ar/therapist/patients')).toBe('/therapist/patients')
  })
})

describe('first visit language', () => {
  it('prefers the saved choice, then an Arabic browser, then English', () => {
    expect(preferredLang('lang=ar', ['en-US'])).toBe('ar')
    expect(preferredLang('theme=x; lang=ar', ['en-US'])).toBe('ar')
    expect(preferredLang('', ['ar-EG', 'en'])).toBe('ar')
    expect(preferredLang('', ['fr-FR', 'en-GB'])).toBe('en')
    expect(preferredLang('', ['fr-FR'])).toBe('en')
    expect(savedLang('other=1; lang=xx')).toBeNull()
  })
})

describe('formatting', () => {
  it('uses Western digits in Arabic', () => {
    expect(formatPercent(89, 'ar')).toMatch(/89/)
    expect(formatPercent(89, 'en')).toBe('89%')
  })

  it('turns Arabic-Indic digits typed on the keyboard into 0-9', () => {
    expect(normaliseDigits('٠١٢٣٤٥٦٧٨٩')).toBe('0123456789')
    expect(normaliseDigits('۱۲۳ abc 45')).toBe('123 abc 45')
  })
})

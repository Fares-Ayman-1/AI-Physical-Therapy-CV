// The privacy notice and terms of use (public, /en/privacy and /ar/privacy). Linked from sign-up (S3), the
// welcome consent (P1), settings (P9) and the landing footer. The text is a DRAFT until a lawyer has checked it
// (TODO-PRODUCTION.md); its version is the consent version the patient agrees to (backend CONSENT_VERSION).
import { FileText } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { BrandMark } from '../../components/BrandMark'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import { Notice } from '../../components/Notice'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'

export const NOTICE_VERSION = '2026-10'

/** Each section: its paragraphs (p1..) and list items (i1..) in the message files under legal.<id>. */
const SECTIONS: { id: string; paragraphs: number; items: number }[] = [
  { id: 'who', paragraphs: 2, items: 0 },
  { id: 'collect', paragraphs: 1, items: 4 },
  { id: 'camera', paragraphs: 1, items: 0 },
  { id: 'use', paragraphs: 1, items: 0 },
  { id: 'consent', paragraphs: 2, items: 0 },
  { id: 'share', paragraphs: 1, items: 5 },
  { id: 'keep', paragraphs: 1, items: 0 },
  { id: 'rights', paragraphs: 1, items: 0 },
  { id: 'security', paragraphs: 1, items: 0 },
  { id: 'cookies', paragraphs: 1, items: 0 },
  { id: 'terms', paragraphs: 0, items: 5 },
]

const count = (n: number) => Array.from({ length: n }, (_, i) => i + 1)

export function Privacy() {
  const { t } = useTranslation()
  const lang = useLang()
  usePageTitle(t('legal.pageTitle'))
  return (
    <div className="simple-page">
      <header className="simple-page__top">
        <BrandMark to={localeHref('/', lang)} />
        <LanguageSwitch />
      </header>
      <main className="legal enter" id="main">
        <header className="legal__head">
          <span className="legal__icon">
            <Icon icon={FileText} size={22} />
          </span>
          <h1>{t('legal.title')}</h1>
          <p className="legal__version">{t('legal.version', { version: NOTICE_VERSION })}</p>
        </header>
        <Notice tone="info">{t('legal.draft')}</Notice>
        <nav className="legal__toc card" aria-labelledby="legal-toc">
          <h2 id="legal-toc">{t('legal.contents')}</h2>
          <ol>
            {SECTIONS.map((s) => (
              <li key={s.id}>
                <a href={`#${s.id}`}>{t(`legal.${s.id}.title`)}</a>
              </li>
            ))}
          </ol>
        </nav>
        {SECTIONS.map((s) => (
          <section key={s.id} id={s.id} className="legal__section" aria-labelledby={`${s.id}-title`}>
            <h2 id={`${s.id}-title`}>{t(`legal.${s.id}.title`)}</h2>
            {count(s.paragraphs).map((n) => (
              <p key={n}>{t(`legal.${s.id}.p${n}`)}</p>
            ))}
            {s.items ? (
              <ul>
                {count(s.items).map((n) => (
                  <li key={n}>{t(`legal.${s.id}.i${n}`)}</li>
                ))}
              </ul>
            ) : null}
          </section>
        ))}
        <Button variant="secondary" to={localeHref('/', lang)}>
          {t('notFound.home')}
        </Button>
      </main>
    </div>
  )
}

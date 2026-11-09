// Stand-in for a page that is built in a later Phase 5 step, so the navigation can be checked now.
// Removed when the last page is built.
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { usePageTitle } from '../usePageTitle'

export function Placeholder({ titleKey, children }: { titleKey: string; children?: ReactNode }) {
  const { t } = useTranslation()
  usePageTitle(t(titleKey))
  return (
    <section className="placeholder enter">
      <h1>{t(titleKey)}</h1>
      <p>{t('pages.comingNext')}</p>
      {children}
    </section>
  )
}

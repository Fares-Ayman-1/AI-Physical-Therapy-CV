// Stand-in for a page that is built in a later Phase 5 step, so the navigation can be checked now.
// Removed when the last page is built.
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { Button } from '../components/Button'
import { localeHref } from '../i18n/href'
import { useLang } from '../i18n/useLang'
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

/** Patients sign out from Settings (P9); until P9 is built, the stand-in page carries the button. */
export function SignOutButton() {
  const { t } = useTranslation()
  const { signOut } = useAuth()
  const navigate = useNavigate()
  const lang = useLang()
  return (
    <Button
      variant="secondary"
      onClick={async () => {
        await signOut()
        navigate(localeHref('/sign-in', lang), { replace: true })
      }}
    >
      {t('nav.signOut')}
    </Button>
  )
}

// A link to the privacy notice and terms inside a form's checkbox label. It opens in a new tab, so a
// half-filled form is not lost; the click does not tick the box.
import type { ReactNode } from 'react'

import { localeHref } from '../i18n/href'
import { useLang } from '../i18n/useLang'

export function LegalLink({ children }: { children?: ReactNode }) {
  const lang = useLang()
  return (
    <a className="legal__link" href={localeHref('/privacy', lang)} target="_blank" rel="noopener">
      {children}
    </a>
  )
}

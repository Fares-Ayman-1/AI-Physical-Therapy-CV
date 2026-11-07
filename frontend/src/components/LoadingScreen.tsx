import { LoaderCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { BrandMark } from './BrandMark'
import { Icon } from './Icon'

/** Full-page wait while the login is restored. Calm: the brand and a small spinner, no skeleton flash. */
export function LoadingScreen() {
  const { t } = useTranslation()
  return (
    <div className="loading-screen" role="status">
      <BrandMark size={44} wordmark={false} />
      <Icon icon={LoaderCircle} className="spin" size={24} />
      <span className="sr-only">{t('app.loading')}</span>
    </div>
  )
}

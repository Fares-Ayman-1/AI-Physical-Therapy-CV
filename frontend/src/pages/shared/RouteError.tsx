// The page shown when a page crashes or its code cannot be loaded (for example a stale page after a new
// version went live). A 404 from the router shows the usual not-found page instead.
import { RotateCw } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { isRouteErrorResponse, useRouteError } from 'react-router-dom'

import { BrandMark } from '../../components/BrandMark'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { NotFound } from './NotFound'

export function RouteError() {
  const error = useRouteError()
  if (isRouteErrorResponse(error) && error.status === 404) return <NotFound />
  return <Crash error={error} />
}

function Crash({ error }: { error: unknown }) {
  const { t } = useTranslation()
  const lang = useLang()
  usePageTitle(t('routeError.pageTitle'))
  useEffect(() => {
    console.error(error)
  }, [error])
  return (
    <div className="simple-page">
      <header className="simple-page__top">
        <BrandMark to={localeHref('/', lang)} />
      </header>
      <main className="simple-page__center">
        <section className="simple-page__card card enter" role="alert">
          <h1>{t('routeError.title')}</h1>
          <p>{t('routeError.body')}</p>
          <Button onClick={() => window.location.reload()}>
            <Icon icon={RotateCw} size={18} />
            {t('routeError.reload')}
          </Button>
          <a className="legal__link" href={localeHref('/', lang)}>
            {t('routeError.home')}
          </a>
        </section>
      </main>
    </div>
  )
}

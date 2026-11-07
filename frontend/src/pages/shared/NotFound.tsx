// 404 inside a language (/en/anything, /ar/anything).
import { useTranslation } from 'react-i18next'

import { BrandMark } from '../../components/BrandMark'
import { Button } from '../../components/Button'
import { LanguageSwitch } from '../../components/LanguageSwitch'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'

export function NotFound() {
  const { t } = useTranslation()
  const lang = useLang()
  usePageTitle(t('notFound.pageTitle'))
  return (
    <div className="simple-page">
      <header className="simple-page__top">
        <BrandMark to={localeHref('/', lang)} />
        <LanguageSwitch />
      </header>
      <main className="simple-page__center">
        <section className="simple-page__card card enter">
          <h1>{t('notFound.title')}</h1>
          <p>{t('notFound.body')}</p>
          <Button to={localeHref('/', lang)}>{t('notFound.home')}</Button>
        </section>
      </main>
    </div>
  )
}

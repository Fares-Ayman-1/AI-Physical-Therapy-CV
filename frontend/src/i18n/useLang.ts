import { useParams } from 'react-router-dom'

import type { Lang } from './config'
import { DEFAULT_LANG, isLang } from './config'

/** The language of the current page, from the /:lang part of the URL. */
export function useLang(): Lang {
  const { lang } = useParams()
  return isLang(lang) ? lang : DEFAULT_LANG
}

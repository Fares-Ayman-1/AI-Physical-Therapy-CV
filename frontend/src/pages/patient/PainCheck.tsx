// P6 Pain check (design/screens/patient/06-pain-check): 0-10 after the exercise. At 7 or more the patient
// is told to stop for today and contact the physiotherapist; the API raises the alert.
import { useQueryClient } from '@tanstack/react-query'
import { ArrowRight, BriefcaseMedical, CircleCheck, Frown, Meh, Smile } from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'

import { ApiError } from '../../api/client'
import type { PainResult } from '../../api/patient'
import { savePain, useSessionReport, useToday } from '../../api/patient'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice, PrivacyNote } from '../../components/Notice'
import { formatNumber } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { requestError } from '../shared/authForm'
import { PageBar } from './common'
import { painBand, STOP_PAIN } from './helpers'
import './patient.css'

export function PainCheck() {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const { sessionId } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const report = useSessionReport(sessionId, lang)
  const today = useToday()
  usePageTitle(t('patient.pain.pageTitle'))

  const [pain, setPain] = useState<number | null>(null)
  const [note, setNote] = useState('')
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<PainResult | null>(null)
  const summary = localeHref(`/patient/session/${sessionId}`, lang)
  const therapist = today.data?.therapist_name ?? ''

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (pain === null) return setError(t('patient.pain.choose'))
    setBusy(true)
    setError(undefined)
    try {
      const saved = await savePain(sessionId!, pain, note.trim() || null)
      await queryClient.invalidateQueries({ queryKey: ['me'] })
      await queryClient.invalidateQueries({ queryKey: ['session', sessionId] })
      if (saved.stop_advised) setResult(saved)
      else navigate(summary, { replace: true })
    } catch (e) {
      if (e instanceof ApiError && e.code === 'pain_already_logged') return navigate(summary, { replace: true })
      setError(requestError(e, t, (key) => i18n.exists(key)))
    } finally {
      setBusy(false)
    }
  }

  if (result) {
    return (
      <div className="pt-page">
        <PageBar to={summary} close title={report.data?.exercise_name ?? ''} />
        <main className="pt-narrow enter">
          <div className="pt-stop card" role="alert">
            <Icon icon={BriefcaseMedical} size={32} />
            <h1>{t('patient.pain.stopTitle')}</h1>
            <p>{t('patient.pain.stopBody', { therapist })}</p>
            {result.alert_raised ? <p className="pt-muted">{t('patient.pain.alerted', { therapist })}</p> : null}
            <Button to={summary} size="lg" block>
              {t('patient.pain.seeSummary')}
              <Icon icon={ArrowRight} directional />
            </Button>
          </div>
        </main>
      </div>
    )
  }

  return (
    <div className="pt-page">
      <PageBar to={summary} close title={report.data?.exercise_name ?? ''} />
      <main className="pt-narrow enter">
        <p className="pt-pill">
          <Icon icon={CircleCheck} size={16} />
          {t('patient.pain.complete')}
        </p>
        <h1 className="pt-title">{t('patient.pain.title')}</h1>
        <p className="pt-lead">{t('patient.pain.intro')}</p>

        <form className="pt-form" onSubmit={submit} noValidate>
          <fieldset className="pt-pain card">
            <legend className="sr-only">{t('patient.pain.title')}</legend>
            <p className="pt-pain__selected" aria-live="polite">
              {pain === null
                ? t('patient.pain.none')
                : t('patient.pain.selected', { band: t(`patient.pain.band.${painBand(pain)}`), pain: formatNumber(pain, lang) })}
            </p>
            <div className="pt-pain__scale">
              {Array.from({ length: 11 }, (_, n) => (
                <label key={n} className={`pt-pain__n pt-pain__n--${painBand(n)}${pain === n ? ' is-checked' : ''}`}>
                  <input type="radio" name="pain" value={n} checked={pain === n} onChange={() => { setPain(n); setError(undefined) }} />
                  <span>{formatNumber(n, lang)}</span>
                </label>
              ))}
            </div>
            <div className="pt-pain__legend" aria-hidden="true">
              <span><Icon icon={Smile} size={18} />{t('patient.pain.legendNone', { n: formatNumber(0, lang) })}</span>
              <span><Icon icon={Meh} size={18} />{t('patient.pain.legendModerate', { n: formatNumber(5, lang) })}</span>
              <span><Icon icon={Frown} size={18} />{t('patient.pain.legendSevere', { n: formatNumber(10, lang) })}</span>
            </div>
          </fieldset>

          <div className="field">
            <label className="field__label" htmlFor="pain-note">
              {t('patient.pain.note')}
            </label>
            <textarea
              id="pain-note"
              className="field__input pt-textarea"
              maxLength={200}
              rows={3}
              value={note}
              placeholder={t('patient.pain.notePlaceholder')}
              onChange={(e) => setNote(e.target.value)}
            />
            <p className="field__hint">{t('patient.pain.noteCount', { n: formatNumber(note.length, lang), max: formatNumber(200, lang) })}</p>
          </div>

          {error ? (
            <Notice tone="error" live>
              {error}
            </Notice>
          ) : null}
          {/* Off until a number is chosen: in the first test on real people (3 December 2026) both testers pressed it
              first, and the numbers had scrolled out of sight. */}
          <Button type="submit" size="lg" block loading={busy} disabled={pain === null} aria-describedby={pain === null ? 'pain-needed' : undefined}>
            {t('patient.pain.save')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
          {pain === null ? <p id="pain-needed" className="field__hint pt-pain__needed">{t('patient.pain.needed')}</p> : null}
        </form>

        <Notice icon={BriefcaseMedical} title={t('patient.pain.ruleTitle', { n: formatNumber(STOP_PAIN, lang) })}>
          {t('patient.pain.ruleBody', { therapist })}
        </Notice>
        <PrivacyNote />
      </main>
    </div>
  )
}

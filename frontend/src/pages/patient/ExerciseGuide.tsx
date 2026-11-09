// P3 Exercise guide (design/screens/patient/03-exercise-guide): why, muscles, steps and common mistakes,
// then "Set up camera". The demo video is a placeholder until the team records them (TODO-PRODUCTION 5).
import { ArrowRight, Clapperboard, Repeat, Smartphone, Target, Timer, TriangleAlert, Video } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useParams } from 'react-router-dom'

import type { PlanRow } from '../../api/patient'
import { useExercise, usePlan } from '../../api/patient'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { PrivacyNote } from '../../components/Notice'
import { formatNumber } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { usePageTitle } from '../../usePageTitle'
import { PageBar, QueryView } from './common'
import { useAngle } from './helpers'
import './patient.css'

export function ExerciseGuide() {
  const { t } = useTranslation()
  const lang = useLang()
  const { rowId } = useParams()
  const plan = usePlan()
  const today = localeHref('/patient/today', lang)
  return (
    <div className="pt-page">
      <QueryView query={plan}>
        {(data) => {
          const row = data?.rows.find((r) => r.id === rowId)
          if (!row) {
            return (
              <>
                <PageBar to={today} title={t('patient.guide.missingTitle')} />
                <main className="pt-narrow">
                  <p className="pt-lead">{t('patient.guide.missingBody')}</p>
                  <Button to={today}>{t('patient.backToToday')}</Button>
                </main>
              </>
            )
          }
          return <Guide row={row} />
        }}
      </QueryView>
    </div>
  )
}

function Guide({ row }: { row: PlanRow }) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const exercise = useExercise(row.exercise_id)
  usePageTitle(row.exercise_name)
  const subtitle = t('patient.guide.subtitle', { side: t(`patient.side.${row.side}`), week: formatNumber(row.week_no, lang) })

  return (
    <>
      <PageBar to={localeHref('/patient/today', lang)} title={row.exercise_name} subtitle={subtitle} />
      <main className="pt-narrow pt-guide enter">
        <div className="pt-demo" role="img" aria-label={t('patient.guide.demoMissing')}>
          <Icon icon={Clapperboard} size={32} />
          <p>{t('patient.guide.demoMissing')}</p>
        </div>

        <ul className="pt-facts">
          <li className="pt-chip">
            <Icon icon={Repeat} size={14} />
            {t('patient.today.dose', { sets: formatNumber(row.sets, lang), reps: formatNumber(row.reps, lang) })}
          </li>
          {row.target_angle !== null ? (
            <li className="pt-chip pt-chip--target">
              <Icon icon={Target} size={14} />
              {t('patient.today.target', { angle: angle(row.target_angle) })}
            </li>
          ) : null}
          <li className="pt-chip">
            <Icon icon={Timer} size={14} />
            {t('patient.guide.rest', { seconds: formatNumber(row.rest_seconds, lang) })}
          </li>
          <li className="pt-chip">
            <Icon icon={row.camera_view === 'side' ? Video : Smartphone} size={14} />
            {t(`patient.camera.${row.camera_view}`)}
          </li>
        </ul>

        <QueryView query={exercise}>
          {(ex) => (
            <>
              {ex.purpose ? (
                <section className="pt-block card">
                  <h2>{t('patient.guide.why')}</h2>
                  <p>{ex.purpose}</p>
                </section>
              ) : null}
              {ex.muscles.length ? (
                <section className="pt-block card">
                  <h2>{t('patient.guide.muscles')}</h2>
                  <ul className="pt-tags">
                    {ex.muscles.map((m) => (
                      <li key={m} className="pt-chip">
                        {m}
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              {ex.steps.length ? (
                <section className="pt-block card">
                  <h2>{t('patient.guide.how')}</h2>
                  <ol className="pt-steps">
                    {ex.steps.map((s, i) => (
                      <li key={s}>
                        <span className="pt-steps__no" aria-hidden="true">
                          {formatNumber(i + 1, lang)}
                        </span>
                        <span>{s}</span>
                      </li>
                    ))}
                  </ol>
                </section>
              ) : null}
              {ex.mistakes.length ? (
                <section className="pt-block">
                  <h2>{t('patient.guide.mistakes')}</h2>
                  <ul className="pt-mistakes">
                    {ex.mistakes.map((m) => (
                      <li key={m.code} className="pt-mistake">
                        <Icon icon={TriangleAlert} size={18} />
                        <div>
                          <p className="pt-mistake__label">{m.label}</p>
                          <p>{m.message}</p>
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
            </>
          )}
        </QueryView>
        <PrivacyNote />
      </main>
      <div className="pt-sticky">
        <Button to={localeHref(`/patient/exercise/${row.id}/session`, lang)} size="lg" block>
          {t('patient.guide.setUpCamera')}
          <Icon icon={ArrowRight} directional />
        </Button>
      </div>
    </>
  )
}

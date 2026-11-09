// T3 Add a patient (design/screens/therapist/03-add-patient): a dialog over the patient list. The patient
// gets an invitation e-mail; the plan builder opens next.
import { useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Mail, UserPlus, X } from 'lucide-react'
import type { FormEvent } from 'react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'

import { ApiError } from '../../api/client'
import type { Side } from '../../api/therapist'
import { createPatient } from '../../api/therapist'
import { Button } from '../../components/Button'
import { Icon } from '../../components/Icon'
import { Notice } from '../../components/Notice'
import { SegmentedControl } from '../../components/SegmentedControl'
import { TextField } from '../../components/TextField'
import type { Lang } from '../../i18n/config'
import { normaliseDigits } from '../../i18n/format'
import { localeHref } from '../../i18n/href'
import { useLang } from '../../i18n/useLang'
import { emailProblem, requestError } from '../shared/authForm'

type Errors = Partial<Record<'full_name' | 'email' | 'condition' | 'form', string>>

export function AddPatient({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const dialog = useRef<HTMLDialogElement>(null)
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [birth, setBirth] = useState('')
  const [condition, setCondition] = useState('')
  const [side, setSide] = useState<Side>('right')
  const [language, setLanguage] = useState<Lang>('ar')
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const d = dialog.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const emailKey = emailProblem(email)
    const found: Errors = {
      full_name: fullName.trim() ? undefined : t('errors.required'),
      email: emailKey ? t(emailKey) : undefined,
      condition: condition.trim() ? undefined : t('errors.required'),
    }
    setErrors(found)
    if (Object.values(found).some(Boolean)) return
    setBusy(true)
    try {
      const patient = await createPatient({
        full_name: fullName.trim(),
        email: email.trim(),
        phone: phone.trim() || null,
        date_of_birth: birth || null,
        condition: condition.trim(),
        affected_side: side,
        preferred_language: language,
      })
      await queryClient.invalidateQueries({ queryKey: ['t'] })
      onClose()
      navigate(localeHref(`/therapist/patients/${patient.id}/plan`, lang), { state: { added: true } })
    } catch (e) {
      if (e instanceof ApiError && e.code === 'email_in_use') setErrors({ email: t('therapist.add.emailInUse') })
      else setErrors({ form: requestError(e, t, (key) => i18n.exists(key)) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <dialog ref={dialog} className="tp-dialog" aria-labelledby="add-title" onClose={onClose} onCancel={onClose}>
      <form className="tp-dialog__body" onSubmit={submit} noValidate>
        <header className="tp-dialog__head">
          <span className="tp-dialog__icon">
            <Icon icon={UserPlus} size={22} />
          </span>
          <div>
            <h2 id="add-title">{t('therapist.add.title')}</h2>
            <p className="tp-muted">{t('therapist.add.intro')}</p>
          </div>
          <button type="button" className="tp-icon-btn" onClick={onClose}>
            <Icon icon={X} size={22} />
            <span className="sr-only">{t('common.close')}</span>
          </button>
        </header>

        <div className="tp-form-grid">
          <TextField label={t('therapist.add.name')} name="full_name" autoComplete="off" value={fullName} maxLength={120}
            onChange={(e) => setFullName(e.target.value)} error={errors.full_name} required />
          <TextField label={t('therapist.add.email')} name="email" type="email" dir="ltr" icon={Mail} autoComplete="off"
            value={email} onChange={(e) => setEmail(normaliseDigits(e.target.value))} error={errors.email} required />
          <TextField label={t('therapist.add.phone')} name="phone" type="tel" dir="ltr" autoComplete="off" maxLength={20}
            value={phone} onChange={(e) => setPhone(normaliseDigits(e.target.value))} />
          <TextField label={t('therapist.add.birth')} name="date_of_birth" type="date" dir="ltr" value={birth}
            onChange={(e) => setBirth(e.target.value)} />
          <TextField className="tp-span-2" label={t('therapist.add.condition')} name="condition" maxLength={200}
            hint={t('therapist.add.conditionHint')} value={condition} onChange={(e) => setCondition(e.target.value)}
            error={errors.condition} required />
          <div className="field">
            <span className="field__label" aria-hidden="true">{t('therapist.add.side')}</span>
            <SegmentedControl legend={t('therapist.add.side')} name="side" value={side} onChange={setSide}
              options={(['left', 'right', 'both'] as const).map((s) => ({ value: s, label: t(`patient.side.${s}`) }))} />
          </div>
          <div className="field">
            <span className="field__label" aria-hidden="true">{t('therapist.add.language')}</span>
            <SegmentedControl legend={t('therapist.add.language')} name="preferred_language" value={language} onChange={setLanguage}
              options={[{ value: 'ar', label: t('lang.ar') }, { value: 'en', label: t('lang.en') }]} />
          </div>
        </div>

        <Notice>{t('therapist.add.note')}</Notice>
        {errors.form ? <Notice tone="error" live>{errors.form}</Notice> : null}

        <footer className="tp-dialog__foot">
          <Button variant="secondary" onClick={onClose}>{t('therapist.add.cancel')}</Button>
          <Button type="submit" loading={busy}>
            {t('therapist.add.submit')}
            {busy ? null : <Icon icon={ArrowRight} directional />}
          </Button>
        </footer>
      </form>
    </dialog>
  )
}

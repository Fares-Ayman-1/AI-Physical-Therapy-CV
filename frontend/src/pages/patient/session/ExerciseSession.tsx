// P4 camera check + P5 live session + the rest between sets (design/screens/patient/04-camera-setup and
// 05-live-session). One page, so the camera and the pose model stay on from the check to the last set.
// The video is analysed in this browser and never sent anywhere; only the numbers are saved at the end.
// Loaded on its own (React.lazy): MediaPipe is only downloaded by people who start an exercise.
import type { PoseLandmarker } from '@mediapipe/tasks-vision'
import { Check, CircleAlert, LoaderCircle, Lock, Pause, Play, RefreshCw, Square, Volume2, VolumeX, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'

import type { ExerciseDetail as ApiExercise, PlanRow, SessionIn } from '../../../api/patient'
import { useExercise, usePlan, useSettings } from '../../../api/patient'
import { Button } from '../../../components/Button'
import { Icon } from '../../../components/Icon'
import { formatNumber } from '../../../i18n/format'
import { localeHref } from '../../../i18n/href'
import { useLang } from '../../../i18n/useLang'
import { usePageTitle } from '../../../usePageTitle'
import { CameraError, isMirrored, startCamera, stopCamera } from '../../../live/camera'
import type { Exercise } from '../../../live/engine/exercise'
import { buildExercise, progress, sign } from '../../../live/engine/exercise'
import type { MessageKind } from '../../../live/engine/feedback'
import { Feedback } from '../../../live/engine/feedback'
import type { RepResult } from '../../../live/engine/session'
import { isCorrect } from '../../../live/engine/session'
import { ExerciseTracker } from '../../../live/engine/tracker'
import { drawOverlay, overlayColors } from '../../../live/overlay'
import { getConfidenceModel, getRecognitionModel, type Recognised } from '../../../live/model/advanced'
import { getClinicalModel, type Rep as ClinicalRep } from '../../../live/model/clinical'
import { BUNDLE, getQualityModel } from '../../../live/model/quality'
import { send } from '../../../live/pending'
import { canRecord, keepVideo, VideoRecorder } from '../../../live/recording'
import type { PoseFrame } from '../../../live/pose'
import { detect, getPoseModel, MODEL_VERSION, POSE_SHORT } from '../../../live/pose'
import { canSpeak, speak, stopSpeaking } from '../../../live/voice'
import { PageBar, QueryView, RepStrip } from '../common'
import { useAngle } from '../helpers'
import './session.css'

/** The simulated person's picture size (development only, see live/simulate.ts). */
const SIM_SIZE = { w: 640, h: 480 }

type Phase = 'starting' | 'setup' | 'live' | 'paused' | 'rest' | 'saving' | 'failed'
type Problem = 'camera-denied' | 'camera-missing' | 'camera-insecure' | 'camera-failed' | 'model' | 'not-tracked'

export default function ExerciseSession() {
  const { t } = useTranslation()
  const lang = useLang()
  const { rowId } = useParams()
  const plan = usePlan()
  const back = localeHref(`/patient/exercise/${rowId}`, lang)
  return (
    <QueryView query={plan}>
      {(data) => {
        const row = data?.rows.find((r) => r.id === rowId)
        if (!row) {
          return (
            <div className="pt-page">
              <PageBar to={localeHref('/patient/today', lang)} title={t('patient.guide.missingTitle')} />
              <main className="pt-narrow">
                <p className="pt-lead">{t('patient.guide.missingBody')}</p>
              </main>
            </div>
          )
        }
        return <WithExercise row={row} back={back} />
      }}
    </QueryView>
  )
}

function WithExercise({ row, back }: { row: PlanRow; back: string }) {
  const exercise = useExercise(row.exercise_id)
  const settings = useSettings()
  return (
    <QueryView query={exercise}>
      {(detail) => <SessionRunner row={row} detail={detail} back={back} voiceOn={settings.data?.voice_enabled ?? true} speed={settings.data?.voice_speed ?? 'normal'} />}
    </QueryView>
  )
}

function SessionRunner({ row, detail, back, voiceOn, speed }: {
  row: PlanRow
  detail: ApiExercise
  back: string
  voiceOn: boolean
  speed: 'slow' | 'normal' | 'fast'
}) {
  const { t } = useTranslation()
  const lang = useLang()
  const angle = useAngle()
  const navigate = useNavigate()
  usePageTitle(detail.name)

  const exercise = useMemo<Exercise | null>(() => {
    try {
      return buildExercise(detail, row.target_angle)
    } catch {
      return null
    }
  }, [detail, row.target_angle])

  const [phase, setPhase] = useState<Phase>('starting')
  const [problem, setProblem] = useState<Problem | null>(exercise ? null : 'not-tracked')
  const [attempt, setAttempt] = useState(0)
  const [joints, setJoints] = useState<Record<string, boolean>>({})
  const [setNo, setSetNo] = useState(1)
  const [count, setCount] = useState(0)
  const [message, setMessage] = useState<{ text: string; kind: MessageKind } | null>(null)
  const [reps, setReps] = useState<RepResult[]>([])
  const [restLeft, setRestLeft] = useState(0)
  const [voice, setVoice] = useState(voiceOn && canSpeak())
  const [confirmExit, setConfirmExit] = useState(false)
  const [saveError, setSaveError] = useState(false)
  const [mirrored, setMirrored] = useState(true)

  const video = useRef<HTMLVideoElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const angleText = useRef<HTMLSpanElement>(null)
  const angleHint = useRef<HTMLSpanElement>(null)
  const angleFill = useRef<HTMLSpanElement>(null)
  const phaseRef = useRef<Phase>('starting')
  const engine = useRef<{ tracker: ExerciseTracker; feedback: Feedback } | null>(null)
  const timing = useRef({ startedAt: '', frames: 0, liveSeconds: 0, lastFrame: 0 })
  const payload = useRef<SessionIn | null>(null)
  // Model A's quality per rep (rep number -> 0-100), worked out in the background while the patient goes on
  const modelQuality = useRef(new Map<number, number>())
  const qualityJobs = useRef<Promise<void>[]>([])
  // models B and E per rep, saved for the physiotherapist only (the patient sees neither; phase 11 decision)
  const modelExercise = useRef(new Map<number, Recognised>())
  const modelConfidence = useRef(new Map<number, number>())
  // each rep's numbers, for model D's clinical score at the end (mini squat and shoulder raises; physiotherapist only)
  const repNumbers = useRef(new Map<number, ClinicalRep>())
  const [lastForm, setLastForm] = useState<{ rep: number; quality: number } | null>(null)
  // the patient's own video: recorded on this device while exercising, offered for saving on the summary page
  const camera = useRef<MediaStream | null>(null)
  const recorder = useRef(new VideoRecorder())
  const recorded = useRef<{ blob: Blob; ext: string } | null>(null)
  const voiceRef = useRef(voice)

  useEffect(() => {
    phaseRef.current = phase
  }, [phase])
  useEffect(() => {
    voiceRef.current = voice
    if (!voice) stopSpeaking()
  }, [voice])

  // Words the engine says, in the page's language.
  const messages = useMemo(
    () => ({ good: t('patient.live.goodRep'), great: t('patient.live.greatRep'), notVisible: t('patient.live.notVisible') }),
    [t],
  )

  const newEngine = useCallback(() => {
    if (!exercise) return
    const fixed = row.side === 'both' ? 'auto' : row.side
    engine.current = {
      tracker: new ExerciseTracker(exercise, messages, fixed),
      feedback: new Feedback((text) => {
        if (voiceRef.current) speak(text, lang, speed)
      }),
    }
  }, [exercise, messages, row.side, lang, speed])

  // Camera, model and the frame loop. Everything stops when the page closes.
  useEffect(() => {
    if (!exercise) return
    let stream: MediaStream | null = null
    let model: PoseLandmarker | null = null
    let frame = 0
    let stopped = false
    let lastVideoTime = -1
    let simulate: ((seconds: number) => PoseFrame) | null = null
    let simStart = 0
    let lastSim = 0
    const colors = overlayColors()
    // Camera frames come with the screen's refresh; the simulated person runs on a timer, so it also works
    // in a background tab.
    const schedule = (fn: () => void) => (simulate ? window.setTimeout(fn, 16) : requestAnimationFrame(fn))
    const unschedule = (id: number) => (simulate ? window.clearTimeout(id) : cancelAnimationFrame(id))
    let wakeLock: { release: () => Promise<void> } | null = null
    const videoRecorder = recorder.current
    newEngine()

    /** The next pose: from the camera through the model, or (development only) from the simulated person.
     *  undefined = no new frame yet. */
    const nextPose = (now: number): { pose: PoseFrame; w: number; h: number } | undefined => {
      if (simulate) {
        if (now - lastSim < 33) return undefined
        lastSim = now
        return { pose: simulate((now - simStart) / 1000), w: SIM_SIZE.w, h: SIM_SIZE.h }
      }
      const v = video.current
      if (!v || !model || v.readyState < 2 || v.currentTime === lastVideoTime) return undefined
      lastVideoTime = v.currentTime
      return { pose: detect(model, v, now), w: v.videoWidth, h: v.videoHeight }
    }

    const loop = () => {
      if (stopped) return
      frame = schedule(loop)
      const c = canvas.current
      const e = engine.current
      const now = performance.now()
      const next = c && e ? nextPose(now) : undefined
      if (!c || !e || !next) return
      const { pose, w, h } = next
      const secs = now / 1000
      const current = phaseRef.current

      if (current === 'setup') {
        const seen = pose ? e.tracker.visibleJoints(pose.vis) : Object.fromEntries(exercise.required.map((j) => [j, false]))
        setJoints((old) => (JSON.stringify(old) === JSON.stringify(seen) ? old : seen))
        drawOverlay(c, w, h, { xy: pose?.xy ?? null, vis: pose?.vis ?? null, side: e.tracker.sides.side, anglePoints: exercise.anglePoints, mistake: false, colors })
        return
      }
      if (current !== 'live') {
        drawOverlay(c, w, h, { xy: pose?.xy ?? null, vis: pose?.vis ?? null, side: e.tracker.sides.side, anglePoints: exercise.anglePoints, mistake: false, colors })
        return
      }

      const tm = timing.current
      if (tm.lastFrame) tm.liveSeconds += Math.min(0.25, (now - tm.lastFrame) / 1000)
      tm.lastFrame = now
      tm.frames += 1
      const res = e.tracker.process(pose?.xy ?? null, pose?.vis ?? null, secs)
      e.feedback.offer(res.messages, secs)
      drawOverlay(c, w, h, { xy: res.xy, vis: pose?.vis ?? null, side: res.side, anglePoints: exercise.anglePoints, mistake: res.liveErrors.size > 0, colors })
      if (res.angle !== null) writeAngle(res.angle)
      const shown = e.feedback.current(secs)
      setMessage((old) => (old?.text === shown?.text && old?.kind === shown?.kind ? old : shown))
      setCount(res.count)
      if (res.rep) {
        const rep = res.rep
        setReps((old) => [...old, rep])
        const features = res.features
        if (features) {
          repNumbers.current.set(rep.number, { summary: features.summary, durationS: features.durationS })
          qualityJobs.current.push(getQualityModel()
            .then((m) => m.quality(features, detail.code, detail.camera_view))
            .then((q) => {
              if (q === null) return
              modelQuality.current.set(rep.number, q)
              setLastForm((old) => (old && old.rep > rep.number ? old : { rep: rep.number, quality: q }))
            })
            .catch(() => undefined)) // no model result: the rep is saved without it
          qualityJobs.current.push(getRecognitionModel()
            .then((m) => m.recognise(features))
            .then((x) => { if (x) modelExercise.current.set(rep.number, x) })
            .catch(() => undefined))
          qualityJobs.current.push(Promise.all([getQualityModel(), getConfidenceModel()])
            .then(([qm, cm]) => cm.confidence(features, qm, detail.code, detail.camera_view))
            .then((c) => { if (c !== null) modelConfidence.current.set(rep.number, c) })
            .catch(() => undefined))
        }
      }
    }

    ;(async () => {
      if (import.meta.env.DEV && new URLSearchParams(window.location.search).has('simulate')) {
        const sim = await import('../../../live/simulate')
        simulate = (seconds) => sim.simulatedPose(exercise, seconds)
        camera.current = canvas.current?.captureStream?.(30) ?? null // no camera: record the drawn person
        simStart = performance.now()
        setMirrored(false)
        setPhase('setup')
        frame = schedule(loop)
        return
      }
      try {
        stream = await startCamera(video.current!)
        if (stopped) return stopCamera(stream)
        camera.current = stream
        setMirrored(isMirrored(stream))
      } catch (e) {
        const p = e instanceof CameraError ? e.problem : 'failed'
        setProblem(`camera-${p}` as Problem)
        return
      }
      try {
        model = await getPoseModel()
      } catch {
        setProblem('model')
        return
      }
      if (stopped) return
      try {
        wakeLock = await (navigator as Navigator & { wakeLock?: { request: (t: 'screen') => Promise<{ release: () => Promise<void> }> } }).wakeLock?.request('screen') ?? null
      } catch {
        wakeLock = null // the screen may dim; the session still works
      }
      setProblem(null)
      setPhase('setup')
      frame = schedule(loop)
      void getQualityModel().catch(() => undefined) // downloaded while the patient gets into position
      void getRecognitionModel().catch(() => undefined)
      void getConfidenceModel().catch(() => undefined)
      void getClinicalModel().catch(() => undefined)
    })()

    return () => {
      stopped = true
      unschedule(frame)
      videoRecorder.discard() // still recording here = the session was left without saving
      camera.current = null
      stopCamera(stream)
      stopSpeaking()
      void wakeLock?.release().catch(() => undefined)
    }
    // writeAngle only touches refs; the loop must not restart when it changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exercise, newEngine, attempt])

  const writeAngle = (value: number) => {
    if (!exercise) return
    if (angleText.current) angleText.current.textContent = angle(value)
    const share = Math.max(0, Math.min(1.15, progress(exercise, value))) / 1.15
    if (angleFill.current) angleFill.current.style.transform = `scaleX(${share})`
    if (angleHint.current && exercise.targetAngle !== null) {
      const left = sign(exercise) * (exercise.targetAngle - value)
      angleHint.current.textContent = left > 2 ? t('patient.live.toGo', { angle: angle(left) }) : t('patient.live.reached')
    }
  }

  // Record only while the patient exercises: not during the camera check, a pause or the rest between sets.
  useEffect(() => {
    if (phase === 'live') recorder.current.record(camera.current)
    else if (phase === 'paused' || phase === 'rest') recorder.current.pause()
  }, [phase])

  const setReps_ = reps.filter((r) => r.setNo === setNo)

  // End of a set: rest, or the end of the exercise.
  useEffect(() => {
    if (phase !== 'live' || count < row.reps) return
    if (setNo < row.sets) {
      setPhase('rest')
      setRestLeft(row.rest_seconds)
    } else {
      void finish('completed')
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [count, phase])

  // The rest countdown; the next set starts by itself at zero.
  useEffect(() => {
    if (phase !== 'rest') return
    if (restLeft <= 0) return startNextSet()
    const id = window.setTimeout(() => setRestLeft((s) => s - 1), 1000)
    return () => window.clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, restLeft])

  const startLive = () => {
    if (!timing.current.startedAt) timing.current.startedAt = new Date().toISOString()
    setPhase('live')
  }

  const startNextSet = () => {
    engine.current?.tracker.nextSet(setNo + 1)
    setSetNo((n) => n + 1)
    setCount(0)
    setMessage(null)
    timing.current.lastFrame = 0
    setPhase('live')
  }

  const finish = async (status: 'completed' | 'stopped_early') => {
    const e = engine.current
    if (!e || !exercise) return
    const done = e.tracker.session.reps
    if (!done.length) {
      navigate(back, { replace: true })
      return
    }
    setPhase('saving')
    stopSpeaking()
    await Promise.race([Promise.allSettled(qualityJobs.current), new Promise((r) => window.setTimeout(r, 3000))])
    const ai = modelQuality.current
    recorded.current ??= await recorder.current.stop()
    // model D: KIMORE's clinical score of the session's reps in order (null for other exercises or too few reps)
    const clinicalReps = done.map((r) => repNumbers.current.get(r.number)).filter((r): r is ClinicalRep => !!r)
    const clinical = ai.size && clinicalReps.length
      ? await Promise.race([
        getClinicalModel().then((m) => m.sessionScore(detail.code, clinicalReps)).catch(() => null),
        new Promise<null>((r) => window.setTimeout(() => r(null), 3000)),
      ])
      : null
    const tm = timing.current
    payload.current ??= {
      client_id: crypto.randomUUID(),
      plan_exercise_id: row.id,
      started_at: tm.startedAt || new Date().toISOString(),
      ended_at: new Date().toISOString(),
      status,
      score: e.tracker.session.score(),
      avg_fps: tm.liveSeconds > 1 ? Math.min(240, Math.round((tm.frames / tm.liveSeconds) * 10) / 10) : null,
      rules_version: detail.rules_version,
      model_version: ai.size ? `${POSE_SHORT} · ${BUNDLE}` : MODEL_VERSION,
      clinical_score: clinical,
      reps: done.map((r) => ({
        set_no: r.setNo,
        rep_no: r.repNo,
        start_angle: clampAngle(r.startAngle),
        peak_angle: clampAngle(r.peakAngle),
        duration_ms: Math.max(1, Math.min(120_000, Math.round(r.durationS * 1000))),
        is_correct: isCorrect(r),
        // with the AI model: its quality (null for a rep it could not judge); without it: the rules' rep score
        quality: ai.size ? (ai.get(r.number) ?? null) : r.score,
        mistakes: r.errors,
        ...(ai.size ? aiAnswers(modelExercise.current.get(r.number), modelConfidence.current.get(r.number)) : {}),
      })),
    }
    await save()
  }

  const save = async () => {
    if (!payload.current) return
    setSaveError(false)
    try {
      const report = await send(payload.current)
      if (recorded.current) {
        keepVideo(report.id, { ...recorded.current, exercise: detail.name, startedAt: payload.current.started_at })
      }
      navigate(localeHref(`/patient/session/${report.id}/pain`, lang), { replace: true })
    } catch {
      setSaveError(true)
    }
  }

  const ready = Object.keys(joints).length > 0 && Object.values(joints).every(Boolean)
  const total = row.sets * row.reps

  if (problem) return <ProblemView problem={problem} back={back} onRetry={() => setAttempt((a) => a + 1)} />

  return (
    <div className={`ls ls--${phase}`}>
      <div className={`ls__camera${mirrored ? ' is-mirrored' : ''}`} aria-hidden="true">
        <video ref={video} className="ls__video" playsInline muted />
        <canvas ref={canvas} className="ls__overlay" />
      </div>

      <header className="ls__top">
        <div className="ls__titles">
          {phase === 'setup' || phase === 'starting' ? null : (
            <span className="ls-chip ls-chip--set">
              <span className="ls-chip__dot" />
              {t('patient.live.set', { set: formatNumber(setNo, lang), sets: formatNumber(row.sets, lang) })}
            </span>
          )}
          <h1 className="ls__name">{detail.name}</h1>
        </div>
        <div className="ls__tools">
          {canSpeak() ? (
            <button type="button" className="ls-icon" onClick={() => setVoice((v) => !v)} aria-pressed={voice}>
              <Icon icon={voice ? Volume2 : VolumeX} size={22} />
              <span className="sr-only">{voice ? t('patient.live.voiceOff') : t('patient.live.voiceOn')}</span>
            </button>
          ) : null}
          <button type="button" className="ls-icon" onClick={() => (reps.length ? setConfirmExit(true) : navigate(back))}>
            <Icon icon={X} size={22} />
            <span className="sr-only">{t('patient.live.close')}</span>
          </button>
        </div>
      </header>

      {phase === 'starting' ? (
        <div className="ls-panel ls-panel--center" role="status">
          <Icon icon={LoaderCircle} size={32} className="spin" />
          <p>{t('patient.live.starting')}</p>
        </div>
      ) : null}

      {phase === 'setup' ? (
        <section className="ls-panel ls-setup" aria-labelledby="setup-title">
          <h2 id="setup-title">{t('patient.setup.title')}</h2>
          <p>{detail.setup_hint ?? t('patient.setup.hint')}</p>
          <ul className="ls-joints">
            {exercise!.required.map((j) => (
              <li key={j} className={joints[j] ? 'is-seen' : ''}>
                <Icon icon={joints[j] ? Check : CircleAlert} size={18} />
                <span>{t(`patient.joints.${j}`)}</span>
                <span className="ls-joints__state">{joints[j] ? t('patient.setup.seen') : t('patient.setup.notSeen')}</span>
              </li>
            ))}
          </ul>
          <p className="ls-setup__count" aria-live="polite">
            {t('patient.setup.count', {
              seen: formatNumber(Object.values(joints).filter(Boolean).length, lang),
              all: formatNumber(exercise!.required.length, lang),
            })}
          </p>
          <Button size="lg" block disabled={!ready} onClick={startLive}>
            <Icon icon={Play} size={18} />
            {t('patient.setup.start')}
          </Button>
          <p className="ls-privacy">
            <Icon icon={Lock} size={14} />
            {t('privacy.short')}
          </p>
          {canRecord() ? <p className="ls-privacy">{t('patient.setup.recordNote')}</p> : null}
        </section>
      ) : null}

      {phase === 'live' || phase === 'paused' ? (
        <>
          <div className="ls-counter" aria-live="off">
            <span className="ls-counter__label">{t('patient.live.reps')}</span>
            <span className="ls-counter__value">
              <strong>{formatNumber(count, lang)}</strong>
              <span>/ {formatNumber(row.reps, lang)}</span>
            </span>
            {lastForm ? (
              <span className="ls-counter__form" title={t('patient.live.aiFormHint')}>
                {t('patient.live.aiForm', { score: formatNumber(Math.round(lastForm.quality), lang) })}
              </span>
            ) : null}
          </div>
          <p className={`ls-feedback ls-feedback--${message?.kind ?? 'none'}`} role="status" aria-live="assertive">
            {message?.text ?? ''}
          </p>
          <section className="ls-panel ls-live" aria-label={t('patient.live.panel')}>
            <div className="ls-angle">
              <span className="ls-angle__label">{exercise!.angleLabel ? t(`patient.joints.${exercise!.anglePoints[1]}`) : ''}</span>
              <span className="ls-angle__value" ref={angleText}>
                {'–'}
              </span>
              {exercise!.targetAngle !== null ? (
                <span className="ls-angle__target">{t('patient.today.target', { angle: angle(exercise!.targetAngle) })}</span>
              ) : null}
              <span className="ls-angle__track" aria-hidden="true">
                <span className="ls-angle__fill" ref={angleFill} />
                <span className="ls-angle__mark" style={{ insetInlineStart: `${(1 / 1.15) * 100}%` }} />
              </span>
              <span className="ls-angle__hint" ref={angleHint} />
            </div>
            <div className="ls-actions">
              {phase === 'live' ? (
                <Button variant="secondary" onClick={() => setPhase('paused')}>
                  <Icon icon={Pause} size={18} />
                  {t('patient.live.pause')}
                </Button>
              ) : (
                <Button variant="secondary" onClick={() => setPhase('live')}>
                  <Icon icon={Play} size={18} />
                  {t('patient.live.resume')}
                </Button>
              )}
              <Button variant="secondary" onClick={() => void finish(reps.length >= total ? 'completed' : 'stopped_early')}>
                <Icon icon={Square} size={16} />
                {t('patient.live.finish')}
              </Button>
            </div>
          </section>
          {phase === 'paused' ? (
            <div className="ls-paused" role="status">
              {t('patient.live.paused')}
            </div>
          ) : null}
        </>
      ) : null}

      {phase === 'rest' ? (
        <section className="ls-panel ls-rest" aria-labelledby="rest-title">
          <p className="ls-chip ls-chip--set">{t('patient.rest.setDone', { set: formatNumber(setNo, lang), sets: formatNumber(row.sets, lang) })}</p>
          <div className="ls-rest__timer" role="timer" aria-live="off">
            <strong>{formatNumber(restLeft, lang)}</strong>
            <span id="rest-title">{t('patient.rest.title')}</span>
          </div>
          <p className="ls-rest__next">
            {t('patient.rest.next', { set: formatNumber(setNo + 1, lang), sets: formatNumber(row.sets, lang), reps: formatNumber(row.reps, lang) })}
          </p>
          <div className="ls-rest__result">
            <p>
              {t('patient.rest.correct', {
                correct: formatNumber(setReps_.filter(isCorrect).length, lang),
                total: formatNumber(setReps_.length, lang),
              })}
            </p>
            <RepStrip reps={setReps_.map((r) => ({ n: r.repNo, correct: isCorrect(r) }))} lang={lang} />
          </div>
          <div className="ls-actions">
            <Button onClick={startNextSet}>
              <Icon icon={Play} size={18} />
              {t('patient.rest.startNow', { set: formatNumber(setNo + 1, lang) })}
            </Button>
          </div>
          <p className="ls-rest__auto">{t('patient.rest.auto')}</p>
        </section>
      ) : null}

      {phase === 'saving' ? (
        <section className="ls-panel ls-panel--center" role={saveError ? 'alert' : 'status'}>
          {saveError ? (
            <>
              <Icon icon={CircleAlert} size={32} />
              <p>{t('patient.live.saveFailed')}</p>
              <div className="ls-actions">
                <Button onClick={() => void save()}>
                  <Icon icon={RefreshCw} size={18} />
                  {t('common.tryAgain')}
                </Button>
                <Button variant="secondary" to={localeHref('/patient/today', lang)}>
                  {t('patient.backToToday')}
                </Button>
              </div>
              <p className="ls-rest__auto">{t('patient.live.savedLater')}</p>
            </>
          ) : (
            <>
              <Icon icon={LoaderCircle} size={32} className="spin" />
              <p>{t('patient.live.saving')}</p>
            </>
          )}
        </section>
      ) : null}

      {confirmExit ? (
        <div className="ls-confirm" role="alertdialog" aria-labelledby="exit-title">
          <div className="ls-panel">
            <h2 id="exit-title">{t('patient.live.exitTitle')}</h2>
            <p>{t('patient.live.exitBody', { count: reps.length })}</p>
            <div className="ls-actions">
              <Button variant="danger" onClick={() => { setConfirmExit(false); void finish('stopped_early') }}>
                {t('patient.live.exitSave')}
              </Button>
              <Button variant="secondary" onClick={() => setConfirmExit(false)}>
                {t('patient.live.exitStay')}
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}

const clampAngle = (a: number) => Math.round(Math.max(0, Math.min(180, a)) * 10) / 10

/** Models B and E for one rep, as the API takes them (3 decimals; null = not judged). */
function aiAnswers(ex: Recognised | undefined, confidence: number | undefined) {
  return {
    ai_exercise: ex?.exercise ?? null,
    ai_exercise_p: ex ? Math.round(ex.p * 1000) / 1000 : null,
    confidence: confidence ?? null,
  }
}

function ProblemView({ problem, back, onRetry }: { problem: Problem; back: string; onRetry: () => void }) {
  const { t } = useTranslation()
  return (
    <div className="pt-page">
      <PageBar to={back} title={t('patient.setup.title')} />
      <main className="pt-narrow">
        <div className="pt-empty card" role="alert">
          <Icon icon={CircleAlert} size={28} />
          <h2>{t(`patient.problem.${problem}.title`)}</h2>
          <p>{t(`patient.problem.${problem}.body`)}</p>
          {problem === 'not-tracked' ? null : (
            <Button onClick={onRetry}>
              <Icon icon={RefreshCw} size={18} />
              {t('common.tryAgain')}
            </Button>
          )}
        </div>
      </main>
    </div>
  )
}

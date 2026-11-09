// The hero's demo: a phone screen showing what the live session looks like. A still picture is drawn first
// (it is also what people with reduced motion, no WebGL or data saver get); on capable devices the 3D scene
// loads afterwards in its own file and fades in over it. The numbers and the message are HTML on top.
import { Lock, Volume2 } from 'lucide-react'
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Icon } from '../../components/Icon'
import { formatNumber } from '../../i18n/format'
import { useLang } from '../../i18n/useLang'
import type { Tier } from './Hero3D'
import type { DemoFrame, Feedback } from './kneeDemo'
import { REPS, REST_ANGLE, shinTurn, STILL, TARGET } from './kneeDemo'

/** Share of the way from hanging (90°) to straight (180°). */
const along = (angle: number) => Math.max(0, Math.min(1, (angle - REST_ANGLE) / (180 - REST_ANGLE)))

const Hero3D = lazy(() => import('./Hero3D'))

type Mode = 'static' | Tier

/** Which hero this device gets. Decided once the page has painted, never before. */
function detectMode(): Mode {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return 'static'
  const nav = navigator as Navigator & { deviceMemory?: number; connection?: { saveData?: boolean } }
  if (nav.connection?.saveData) return 'static'
  const probe = document.createElement('canvas')
  const gl = probe.getContext('webgl2') ?? probe.getContext('webgl')
  if (!gl) return 'static'
  gl.getExtension('WEBGL_lose_context')?.loseContext()
  const lowEnd = (nav.hardwareConcurrency ?? 8) <= 4 || (nav.deviceMemory ?? 8) <= 4
  return lowEnd || window.innerWidth < 768 ? 'lite' : 'full'
}

export function HeroStage() {
  const { t } = useTranslation()
  const lang = useLang()
  const [mode, setMode] = useState<Mode | null>(null)
  const [ready, setReady] = useState(false)
  const [visible, setVisible] = useState(true)
  const [done, setDone] = useState(STILL.done)
  const [feedback, setFeedback] = useState<Feedback>(STILL.feedback)
  const stage = useRef<HTMLDivElement>(null)
  const angleText = useRef<HTMLSpanElement>(null)
  const angleBar = useRef<HTMLSpanElement>(null)
  const drag = useRef(0)
  const dragStart = useRef<number | null>(null)
  const pointer = useRef<{ x: number; y: number } | null>(null)

  useEffect(() => {
    const decide = () => setMode(detectMode())
    const idle = window.requestIdleCallback?.(decide, { timeout: 1500 }) ?? window.setTimeout(decide, 300)
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    const onMotion = () => motion.matches && setMode('static')
    motion.addEventListener('change', onMotion)
    return () => {
      if (window.cancelIdleCallback) window.cancelIdleCallback(idle)
      else window.clearTimeout(idle)
      motion.removeEventListener('change', onMotion)
    }
  }, [])

  // Only draw while the hero is on screen.
  useEffect(() => {
    const el = stage.current
    if (!el) return
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { rootMargin: '100px' })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const writeAngle = useCallback(
    (angle: number) => {
      if (angleText.current) angleText.current.textContent = t('units.degrees', { value: formatNumber(Math.round(angle), lang) })
      if (angleBar.current) angleBar.current.style.transform = `scaleX(${along(angle)})`
    },
    [t, lang],
  )

  // 60 times a second: the angle is written straight into the page; the count and the message only on change.
  const onFrame = useCallback(
    (frame: DemoFrame) => {
      writeAngle(frame.angle)
      setDone(frame.done)
      setFeedback(frame.feedback)
    },
    [writeAngle],
  )

  useEffect(() => writeAngle(STILL.angle), [writeAngle])
  const onReady = useCallback(() => setReady(true), [])

  const live = mode === 'lite' || mode === 'full'
  const showStill = !live || !ready

  return (
    <div
      ref={stage}
      className={`hero-stage${live ? ' hero-stage--live' : ''}`}
      role="img"
      aria-label={t('landing.demo.label')}
      onPointerDown={(e) => {
        if (!live) return
        dragStart.current = e.clientX
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerMove={(e) => {
        if (dragStart.current !== null) drag.current = e.clientX - dragStart.current
        if (e.pointerType === 'mouse') {
          const box = e.currentTarget.getBoundingClientRect()
          pointer.current = { x: ((e.clientX - box.left) / box.width) * 2 - 1, y: ((e.clientY - box.top) / box.height) * 2 - 1 }
        }
      }}
      onPointerLeave={() => {
        pointer.current = null
      }}
      onPointerUp={() => {
        dragStart.current = null
        drag.current = 0
      }}
      onPointerCancel={() => {
        dragStart.current = null
        drag.current = 0
      }}
    >
      <div className="hero-stage__screen" aria-hidden="true">
        <StillFigure hidden={!showStill} />
        {live ? (
          <Suspense fallback={null}>
            <div className={`hero-stage__3d${ready ? ' is-ready' : ''}`}>
              <Hero3D tier={mode} running={visible} drag={drag} pointer={pointer} onFrame={onFrame} onReady={onReady} />
            </div>
          </Suspense>
        ) : null}

        <div className="hero-stage__top">
          <span className="hero-chip">
            <span className="hero-chip__dot" />
            {t('landing.demo.exercise')}
          </span>
          <span className="hero-chip">
            <Icon icon={Volume2} size={14} />
            {t('landing.demo.voice')}
          </span>
        </div>

        <div className="hero-counter">
          <span className="hero-counter__label">{t('landing.demo.reps')}</span>
          <span className="hero-counter__value">
            <strong>{formatNumber(done, lang)}</strong>
            <span>/ {formatNumber(REPS, lang)}</span>
          </span>
          <span className="hero-counter__bar">
            <span style={{ transform: `scaleX(${done / REPS})` }} />
          </span>
        </div>

        <div className="hero-stage__bottom">
          <div className="hero-angle">
            <span className="hero-angle__label">{t('landing.demo.angle')}</span>
            <span className="hero-angle__value" ref={angleText} />
            <span className="hero-angle__target">
              {t('landing.demo.target', { angle: t('units.degrees', { value: formatNumber(TARGET, lang) }) })}
            </span>
            <span className="hero-angle__track">
              <span className="hero-angle__fill" ref={angleBar} />
              <span className="hero-angle__mark" style={{ insetInlineStart: `${along(TARGET) * 100}%` }} />
            </span>
          </div>
          <p className={`hero-feedback hero-feedback--${feedback ?? 'none'}`}>
            {feedback === 'fix' ? t('landing.demo.fix') : feedback === 'good' ? t('landing.demo.good') : null}
          </p>
          <p className="hero-stage__privacy">
            <Icon icon={Lock} size={12} />
            {t('landing.demo.privacy')}
          </p>
        </div>
      </div>
    </div>
  )
}

/** The still picture: the same seated knee extension at the same moment, drawn flat. */
function StillFigure({ hidden }: { hidden: boolean }) {
  const scale = 300 // pixels per metre
  const hip = { x: 70, y: 200 }
  const knee = { x: hip.x + 0.44 * scale, y: hip.y }
  const at = (turn: number, r: number) => ({ x: knee.x + r * Math.sin(turn), y: knee.y + r * Math.cos(turn) })
  const turn = shinTurn(STILL.angle)
  const ankle = at(turn, 0.43 * scale)
  const target = at(shinTurn(TARGET), 0.37 * scale)
  const arcR = 0.15 * scale
  const arcStart = at(0, arcR)
  const arcEnd = at(turn, arcR)
  return (
    <svg className={`hero-stage__still${hidden ? ' is-hidden' : ''}`} viewBox="0 0 360 340" focusable="false">
      <ellipse cx={hip.x + 90} cy={hip.y + 120} rx="140" ry="12" className="hero-stage__shadow" />
      <g className="figure-chair" strokeWidth="6" strokeLinecap="round" fill="none">
        <path d={`M${hip.x - 30} ${hip.y + 22}h150M${hip.x - 20} ${hip.y + 22}l-6 92M${hip.x + 110} ${hip.y + 22}l6 92`} />
      </g>
      <g className="figure-bone" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" fill="none">
        <circle cx={hip.x - 21} cy={hip.y - 152} r="20" />
        <path d={`M${hip.x} ${hip.y}L${hip.x - 18} ${hip.y - 128}L${hip.x + 6} ${hip.y - 66}L${hip.x + 48} ${hip.y - 18}`} />
        <path d={`M${hip.x} ${hip.y}L${knee.x} ${knee.y}L${ankle.x} ${ankle.y}`} />
      </g>
      <path
        className="figure-arc"
        d={`M${arcStart.x} ${arcStart.y}A${arcR} ${arcR} 0 0 0 ${arcEnd.x} ${arcEnd.y}`}
        strokeWidth="5"
        strokeLinecap="round"
        fill="none"
      />
      <path className="figure-arc" d={`M${knee.x} ${knee.y}L${target.x} ${target.y}`} strokeWidth="2.5" strokeDasharray="6 7" opacity="0.7" fill="none" />
      <g className="figure-joint">
        <circle cx={hip.x} cy={hip.y} r="11" />
        <circle cx={knee.x} cy={knee.y} r="12" />
        <circle cx={ankle.x} cy={ankle.y} r="10" />
      </g>
    </svg>
  )
}

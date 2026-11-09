// Draws the skeleton over the camera picture (port of prototype/pt_demo/overlay.py, without text: words
// are HTML, so they are not mirrored with the picture and work in Arabic).
import type { Pose, Side } from './engine/geometry'
import { idx, SKELETON } from './engine/geometry'
import { VISIBLE } from './engine/tracker'

export type OverlayColors = { bone: string; ok: string; error: string; target: string }

export function overlayColors(): OverlayColors {
  const css = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback
  return {
    bone: read('--stage-bone', '#C9D4E3'),
    ok: read('--stage-joint-ok', '#34C77B'),
    error: read('--stage-joint-error', '#FF5A4E'),
    target: read('--stage-target', '#E9A25A'),
  }
}

type Draw = {
  xy: Pose | null
  vis: readonly number[] | null
  side: Side
  /** The three joints of the measured angle, e.g. hip, knee, ankle. */
  anglePoints: readonly string[]
  /** Measured joints turn red while a mistake is on. */
  mistake: boolean
  colors: OverlayColors
}

/** Draws in the picture's own pixels (width × height); CSS scales the canvas with the video. */
export function drawOverlay(canvas: HTMLCanvasElement, w: number, h: number, d: Draw) {
  if (!w || !h) return
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w
    canvas.height = h
  }
  const g = canvas.getContext('2d')
  if (!g) return
  g.clearRect(0, 0, w, h)
  if (!d.xy || !d.vis) return
  const { xy, vis } = d
  const unit = Math.max(2, Math.round(Math.min(w, h) / 160))

  // bones
  g.lineCap = 'round'
  g.lineWidth = unit * 1.6
  g.strokeStyle = d.colors.bone
  g.globalAlpha = 0.85
  for (const [a, b] of SKELETON) {
    if (vis[a] < VISIBLE || vis[b] < VISIBLE) continue
    g.beginPath()
    g.moveTo(xy[a][0], xy[a][1])
    g.lineTo(xy[b][0], xy[b][1])
    g.stroke()
  }
  g.globalAlpha = 1

  // the measured angle: highlighted arms, an arc at the middle joint, the three joints
  const [p, q, r] = d.anglePoints.map((j) => idx(j, d.side))
  const joint = d.mistake ? d.colors.error : d.colors.ok
  if ([p, q, r].every((i) => vis[i] >= VISIBLE)) {
    g.lineWidth = unit * 2.4
    g.strokeStyle = joint
    g.beginPath()
    g.moveTo(xy[p][0], xy[p][1])
    g.lineTo(xy[q][0], xy[q][1])
    g.lineTo(xy[r][0], xy[r][1])
    g.stroke()

    const a1 = Math.atan2(xy[p][1] - xy[q][1], xy[p][0] - xy[q][0])
    const a2 = Math.atan2(xy[r][1] - xy[q][1], xy[r][0] - xy[q][0])
    let delta = a2 - a1
    while (delta > Math.PI) delta -= 2 * Math.PI
    while (delta < -Math.PI) delta += 2 * Math.PI
    g.lineWidth = unit * 1.4
    g.strokeStyle = d.colors.target
    g.beginPath()
    g.arc(xy[q][0], xy[q][1], unit * 14, a1, a1 + delta, delta < 0)
    g.stroke()

    g.fillStyle = joint
    for (const i of [p, q, r]) {
      g.beginPath()
      g.arc(xy[i][0], xy[i][1], unit * (i === q ? 3.4 : 2.6), 0, 2 * Math.PI)
      g.fill()
    }
  }
}

// The landing hero's 3D scene (its own file, loaded only when the device can show it): the skeleton the app
// draws over the camera picture, seated, doing the demo knee extension, with the angle arc and the target.
// Drag to turn it; with a mouse it also leans toward the pointer. All words stay in HTML (HeroStage).
// Plain three.js with named imports, so only the parts used here are downloaded.
import type { RefObject } from 'react'
import { useEffect, useRef } from 'react'
import {
  AmbientLight,
  BoxGeometry,
  CanvasTexture,
  CylinderGeometry,
  DirectionalLight,
  Group,
  InstancedMesh,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  Object3D,
  PerspectiveCamera,
  PlaneGeometry,
  Scene,
  SphereGeometry,
  SRGBColorSpace,
  Vector3,
  WebGLRenderer,
} from 'three'
import type { Material } from 'three'

import type { DemoFrame } from './kneeDemo'
import { demoAt, shinTurn, START_SECONDS, TARGET } from './kneeDemo'

export type Tier = 'lite' | 'full'

type Props = {
  tier: Tier
  /** Pauses drawing while the hero is off screen. */
  running: boolean
  /** Horizontal drag in pixels, written by HeroStage's pointer handlers. */
  drag: RefObject<number>
  /** Pointer position over the stage, -1..1 on both axes (mouse only). */
  pointer: RefObject<{ x: number; y: number } | null>
  onFrame: (frame: DemoFrame) => void
  onReady: () => void
}

/** Colours come from the design tokens (the live camera view's palette). */
function tokens() {
  const css = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback
  return {
    bone: read('--stage-bone', '#C9D4E3'),
    joint: read('--stage-joint-ok', '#34C77B'),
    target: read('--stage-target', '#E9A25A'),
    chair: read('--color-primary-hover', '#24395F'),
  }
}

// Body, in metres, seated on a stool; the hip is the origin, the thigh points along +x.
const HIP = new Vector3(0, 0, 0)
const KNEE = new Vector3(0.44, 0, 0)
const SHIN = 0.43
const SHOULDER = new Vector3(-0.06, 0.52, 0)
const ELBOW = new Vector3(0.02, 0.28, 0.1)
const HAND = new Vector3(0.16, 0.06, 0.12)
const HEAD = new Vector3(-0.07, 0.7, 0)
const OTHER = 0.2 // the resting leg is this far behind
const Y = new Vector3(0, 1, 0)
const ARC_DOTS = 44
const ARC_RADIUS = 0.15
const ARC_MAX = shinTurn(TARGET + 10)

const ankleAt = (turn: number, out = new Vector3()) =>
  out.set(KNEE.x + SHIN * Math.sin(turn), KNEE.y - SHIN * Math.cos(turn), KNEE.z)

/** Places a unit-height cylinder between two points. */
function placeBone(mesh: Mesh, from: Vector3, to: Vector3) {
  const dir = new Vector3().subVectors(to, from)
  mesh.position.copy(from).addScaledVector(dir, 0.5)
  mesh.scale.set(1, dir.length(), 1)
  mesh.quaternion.setFromUnitVectors(Y, dir.normalize())
}

function softShadow(size: number) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const g = canvas.getContext('2d')!
  const gradient = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  gradient.addColorStop(0, 'rgba(0,0,0,0.55)')
  gradient.addColorStop(1, 'rgba(0,0,0,0)')
  g.fillStyle = gradient
  g.fillRect(0, 0, size, size)
  return new CanvasTexture(canvas)
}

/** Builds the scene. Returns the root and a function that poses it for one frame. */
function buildFigure(tier: Tier) {
  const c = tokens()
  const segments = tier === 'full' ? 16 : 10
  const mat = {
    bone: new MeshStandardMaterial({ color: c.bone, roughness: 0.45, metalness: 0.05 }),
    dim: new MeshStandardMaterial({ color: c.bone, roughness: 0.6, transparent: true, opacity: 0.35 }),
    joint: new MeshStandardMaterial({ color: c.joint, emissive: c.joint, emissiveIntensity: 0.35, roughness: 0.3 }),
    target: new MeshStandardMaterial({ color: c.target, emissive: c.target, emissiveIntensity: 0.6, roughness: 0.4 }),
    targetLine: new MeshBasicMaterial({ color: c.target, transparent: true, opacity: 0.45 }),
    chair: new MeshStandardMaterial({ color: c.chair, roughness: 0.8 }),
  }
  const unitCylinder = (r: number) => new CylinderGeometry(r, r, 1, segments)
  const ball = (r: number) => new SphereGeometry(r, segments + 4, segments)

  const root = new Group()
  const body = new Group()
  body.position.set(-0.18, 0.02, 0)
  root.add(body)

  const bone = (from: Vector3, to: Vector3, r: number, m: Material) => {
    const mesh = new Mesh(unitCylinder(r), m)
    placeBone(mesh, from, to)
    body.add(mesh)
    return mesh
  }
  const joint = (at: Vector3, r: number, m: Material) => {
    const mesh = new Mesh(ball(r), m)
    mesh.position.copy(at)
    body.add(mesh)
    return mesh
  }

  // stool
  const seat = new Mesh(new BoxGeometry(0.5, 0.05, 0.46), mat.chair)
  seat.position.set(0.12, -0.06, -OTHER / 2)
  body.add(seat)
  for (const [x, z] of [[-0.08, -0.19], [-0.08, 0.19], [0.32, -0.19], [0.32, 0.19]]) {
    const leg = new Mesh(new BoxGeometry(0.035, 0.5, 0.035), mat.chair)
    leg.position.set(x, -0.33, z - OTHER / 2)
    body.add(leg)
  }

  // the resting leg, behind
  bone(new Vector3(0, 0, -OTHER), new Vector3(KNEE.x, 0, -OTHER), 0.03, mat.dim)
  bone(new Vector3(KNEE.x, 0, -OTHER), new Vector3(KNEE.x + 0.02, -SHIN, -OTHER), 0.03, mat.dim)
  bone(HIP, new Vector3(0, 0, -OTHER), 0.03, mat.dim)

  // body and arm
  bone(HIP, SHOULDER, 0.035, mat.bone)
  bone(SHOULDER, ELBOW, 0.026, mat.bone)
  bone(ELBOW, HAND, 0.024, mat.bone)
  joint(HEAD, 0.1, mat.bone)
  joint(SHOULDER, 0.035, mat.bone)
  joint(ELBOW, 0.03, mat.bone)

  // the measured leg and the three joints the camera must see
  bone(HIP, KNEE, 0.036, mat.bone)
  const shin = new Mesh(unitCylinder(0.032), mat.bone)
  body.add(shin)
  joint(HIP, 0.05, mat.joint)
  joint(KNEE, 0.055, mat.joint)
  const ankle = joint(ankleAt(0), 0.045, mat.joint)

  // the angle arc: dots from "hanging" to a little past the target; only the first ones are shown
  const arc = new InstancedMesh(ball(0.011), mat.target, ARC_DOTS)
  const dummy = new Object3D()
  for (let i = 0; i < ARC_DOTS; i++) {
    const turn = (i / (ARC_DOTS - 1)) * ARC_MAX
    dummy.position.set(KNEE.x + ARC_RADIUS * Math.sin(turn), KNEE.y - ARC_RADIUS * Math.cos(turn), KNEE.z)
    dummy.updateMatrix()
    arc.setMatrixAt(i, dummy.matrix)
  }
  arc.instanceMatrix.needsUpdate = true
  body.add(arc)

  // the dashed target line
  const targetEnd = ankleAt(shinTurn(TARGET)).lerp(KNEE, 0.15)
  for (let i = 0; i < 5; i++) {
    bone(KNEE.clone().lerp(targetEnd, i / 5 + 0.08), KNEE.clone().lerp(targetEnd, i / 5 + 0.18), 0.006, mat.targetLine)
  }

  // soft shadow on the floor (a drawn gradient: real shadows cost too much on phones)
  const floor = new Mesh(new PlaneGeometry(1, 1), new MeshBasicMaterial({ map: softShadow(tier === 'full' ? 128 : 64), transparent: true, depthWrite: false }))
  floor.rotation.x = -Math.PI / 2
  floor.position.set(0.05, -0.6, -0.08)
  floor.scale.set(1.25, 0.8, 1)
  root.add(floor)

  const anklePos = new Vector3()
  const pose = (angle: number) => {
    const turn = shinTurn(angle)
    ankleAt(turn, anklePos)
    placeBone(shin, KNEE, anklePos)
    ankle.position.copy(anklePos)
    arc.count = Math.max(1, Math.round((turn / ARC_MAX) * (ARC_DOTS - 1)) + 1)
  }
  pose(0)
  return { root, pose }
}

export default function Hero3D({ tier, running, drag, pointer, onFrame, onReady }: Props) {
  const host = useRef<HTMLDivElement>(null)
  const runningRef = useRef(running)
  const start = useRef<() => void>(() => {})
  const callbacks = useRef({ onFrame, onReady })
  useEffect(() => {
    callbacks.current = { onFrame, onReady }
  }, [onFrame, onReady])

  useEffect(() => {
    const el = host.current
    if (!el) return
    const renderer = new WebGLRenderer({ antialias: tier === 'full', alpha: true, powerPreference: tier === 'full' ? 'high-performance' : 'low-power' })
    renderer.outputColorSpace = SRGBColorSpace
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, tier === 'full' ? 1.75 : 1)) // the biggest cost on phones
    renderer.setClearColor(0x000000, 0)
    renderer.domElement.className = 'hero-stage__canvas'
    el.appendChild(renderer.domElement)

    const scene = new Scene()
    scene.add(new AmbientLight(0xffffff, 0.75))
    const key = new DirectionalLight(0xffffff, 1.6)
    key.position.set(-1.5, 2.5, 2)
    const rim = new DirectionalLight(0xffffff, 0.4)
    rim.position.set(2, 0.5, -1)
    scene.add(key, rim)
    const camera = new PerspectiveCamera(34, 1, 0.1, 20)
    camera.position.set(0, 0.12, 2.4)

    const { root, pose } = buildFigure(tier)
    scene.add(root)

    const resize = () => {
      const { width, height } = el.getBoundingClientRect()
      if (!width || !height) return
      renderer.setSize(width, height, false)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(el)
    resize()

    const tilt = { x: 0, y: 0 }
    let frameId = 0
    let first = true
    let t = START_SECONDS // demo seconds; only advances while drawing, so a pause carries on where it stopped
    let last = 0
    const loop = (now: number) => {
      if (last) t += Math.min(0.1, (now - last) / 1000)
      last = now
      const frame = demoAt(t)
      pose(frame.angle)
      // Lean toward the pointer and follow the drag; both ease in, so nothing jumps.
      const p = pointer.current
      const wantY = (p ? p.x * 0.35 : 0) + (drag.current ?? 0) * 0.006
      const wantX = p ? -p.y * 0.12 : 0
      tilt.y += (Math.max(-0.9, Math.min(0.9, wantY)) - tilt.y) * 0.06
      tilt.x += (wantX - tilt.x) * 0.06
      root.rotation.set(0.05 + tilt.x, -0.55 + tilt.y, 0)
      root.position.y = Math.sin(t * 0.8) * 0.008 // breathing, barely visible
      renderer.render(scene, camera)
      callbacks.current.onFrame(frame)
      if (first) {
        first = false
        callbacks.current.onReady()
      }
      frameId = runningRef.current ? requestAnimationFrame(loop) : 0
    }
    start.current = () => {
      if (!frameId) {
        last = 0
        frameId = requestAnimationFrame(loop)
      }
    }
    if (runningRef.current) start.current()

    return () => {
      cancelAnimationFrame(frameId)
      observer.disconnect()
      scene.traverse((object) => {
        if (object instanceof Mesh) {
          object.geometry.dispose()
          const materials = Array.isArray(object.material) ? object.material : [object.material]
          materials.forEach((m) => {
            ;(m as MeshBasicMaterial).map?.dispose()
            m.dispose()
          })
        }
      })
      renderer.dispose()
      renderer.domElement.remove()
    }
  }, [tier, drag, pointer])

  // Pause off screen, carry on where it was when it comes back.
  useEffect(() => {
    runningRef.current = running
    if (running) start.current()
  }, [running])

  return <div ref={host} className="hero-stage__host" aria-hidden="true" />
}

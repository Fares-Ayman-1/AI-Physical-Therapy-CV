// The pose model, running in the browser (MediaPipe Tasks Vision). The video is analysed on this device;
// nothing but the numbers worked out from it ever leaves it.
//
// The WebAssembly runtime is served by this app (/mediapipe/wasm, copied from the npm package by
// vite.config.ts). The model file comes from Google's model storage unless VITE_POSE_MODEL_URL points
// elsewhere (TODO-PRODUCTION: serve it from our own domain).
import type { PoseLandmarker } from '@mediapipe/tasks-vision'

import type { Point } from './engine/geometry'

const MODEL_URL =
  import.meta.env.VITE_POSE_MODEL_URL ??
  'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task'

/** Sent with every session, so results can be traced to the model that produced them. */
export const MODEL_VERSION = 'pose_landmarker_lite/float16/1 · tasks-vision 1.2.2'
/** The same, short enough to be followed by the AI models' bundle in the 60 characters the API allows. */
export const POSE_SHORT = 'pose_lite/float16/1 · tv 1.2.2'

export type PoseFrame = { xy: Point[]; vis: number[] } | null

let shared: Promise<PoseLandmarker> | null = null

/** The model is loaded once per visit and reused by every session (it takes a few seconds the first time). */
export function getPoseModel(): Promise<PoseLandmarker> {
  shared ??= loadPoseModel().catch((e) => {
    shared = null // let the next try start over
    throw e
  })
  return shared
}

async function loadPoseModel(): Promise<PoseLandmarker> {
  const { FilesetResolver, PoseLandmarker } = await import('@mediapipe/tasks-vision')
  const fileset = await FilesetResolver.forVisionTasks('/mediapipe/wasm')
  const create = (delegate: 'GPU' | 'CPU') =>
    PoseLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: MODEL_URL, delegate },
      runningMode: 'VIDEO',
      numPoses: 1,
      minPoseDetectionConfidence: 0.5,
      minPosePresenceConfidence: 0.5,
      minTrackingConfidence: 0.5,
    })
  try {
    return await create('GPU')
  } catch {
    return create('CPU') // phones without WebGL2 compute
  }
}

/** Landmarks of the person in the current video frame, in video pixels, or null when nobody is seen. */
export function detect(model: PoseLandmarker, video: HTMLVideoElement, timestampMs: number): PoseFrame {
  const result = model.detectForVideo(video, timestampMs)
  const landmarks = result.landmarks[0]
  if (!landmarks) return null
  const w = video.videoWidth
  const h = video.videoHeight
  return {
    xy: landmarks.map((l) => [l.x * w, l.y * h] as const),
    vis: landmarks.map((l) => l.visibility ?? 0),
  }
}

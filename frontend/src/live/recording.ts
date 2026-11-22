// The patient's own copy of the session video. It is recorded in this browser (MediaRecorder) only while the patient
// exercises, kept in this tab's memory, and never sent anywhere: after the session the summary page offers to save it
// on the device. Leaving or reloading the app throws it away.

/** The formats browsers record, best first (Safari and newer Chrome: MP4; the others: WebM). */
const FORMATS: [mime: string, ext: string][] = [
  ['video/mp4;codecs=avc1', 'mp4'],
  ['video/mp4', 'mp4'],
  ['video/webm;codecs=vp9', 'webm'],
  ['video/webm;codecs=vp8', 'webm'],
  ['video/webm', 'webm'],
]
const BITS_PER_SECOND = 1_000_000 // about 7.5 MB a minute: enough to see the movement, small enough for a phone

export type SessionVideo = { blob: Blob; ext: string; exercise: string; startedAt: string }

export const canRecord = () => typeof MediaRecorder !== 'undefined' && FORMATS.some(([m]) => MediaRecorder.isTypeSupported(m))

export class VideoRecorder {
  private recorder: MediaRecorder | null = null
  private chunks: Blob[] = []
  private ext = 'webm'

  /** Starts (or, after pause(), goes on) recording the camera. Does nothing where the browser cannot record. */
  record(stream: MediaStream | null) {
    if (this.recorder) {
      if (this.recorder.state === 'paused') this.recorder.resume()
      return
    }
    if (!stream || !canRecord()) return
    const [mime, ext] = FORMATS.find(([m]) => MediaRecorder.isTypeSupported(m))!
    this.ext = ext
    try {
      this.recorder = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: BITS_PER_SECOND })
    } catch {
      this.recorder = null // the session goes on without a video
      return
    }
    this.recorder.ondataavailable = (e) => {
      if (e.data.size) this.chunks.push(e.data)
    }
    this.recorder.start(1000) // a chunk a second, so a stop loses at most one second
  }

  /** During a pause or the rest between sets. */
  pause() {
    if (this.recorder?.state === 'recording') this.recorder.pause()
  }

  /** The finished video, or null when nothing was recorded. */
  stop(): Promise<{ blob: Blob; ext: string } | null> {
    const r = this.recorder
    this.recorder = null
    if (!r) return Promise.resolve(null)
    return new Promise((resolve) => {
      r.onstop = () => {
        const blob = new Blob(this.chunks, { type: r.mimeType.split(';')[0] })
        this.chunks = []
        resolve(blob.size ? { blob, ext: this.ext } : null)
      }
      if (r.state === 'inactive') r.onstop(new Event('stop'))
      else r.stop()
    })
  }

  /** Throws the recording away (the patient left without saving the session). */
  discard() {
    void this.stop()
  }
}

// The finished videos of this visit, by session id, until the patient saves or deletes them.
const videos = new Map<string, SessionVideo>()

export const keepVideo = (sessionId: string, video: SessionVideo) => videos.set(sessionId, video)
export const getVideo = (sessionId: string | undefined) => (sessionId ? videos.get(sessionId) ?? null : null)
export const forgetVideo = (sessionId: string) => videos.delete(sessionId)

/** A file name like "mini-squat-2026-11-22-1530.mp4". */
export function videoFileName(v: SessionVideo): string {
  const d = new Date(v.startedAt)
  const pad = (n: number) => String(n).padStart(2, '0')
  const stamp = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}`
  const name = v.exercise.normalize('NFKD').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'session'
  return `${name}-${stamp}.${v.ext}`
}

/** Saves the video on the device (the browser's download; on phones it lands in Downloads or Files). */
export function saveVideo(v: SessionVideo) {
  const url = URL.createObjectURL(v.blob)
  const a = document.createElement('a')
  a.href = url
  a.download = videoFileName(v)
  document.body.append(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

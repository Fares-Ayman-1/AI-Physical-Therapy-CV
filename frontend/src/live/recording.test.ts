import { describe, expect, it } from 'vitest'

import { forgetVideo, getVideo, keepVideo, videoFileName } from './recording'

describe('the session video kept on the device', () => {
  const video = { blob: new Blob(['x']), ext: 'mp4', exercise: 'Mini squat', startedAt: '2026-11-22T15:30:00' }

  it('gets a file name from the exercise and the start time', () => {
    expect(videoFileName(video)).toBe('mini-squat-2026-11-22-1530.mp4')
    expect(videoFileName({ ...video, exercise: 'سكوات', ext: 'webm' })).toBe('session-2026-11-22-1530.webm')
  })

  it('is kept per session until it is deleted', () => {
    expect(getVideo('s1')).toBeNull()
    keepVideo('s1', video)
    expect(getVideo('s1')).toBe(video)
    expect(getVideo(undefined)).toBeNull()
    forgetVideo('s1')
    expect(getVideo('s1')).toBeNull()
  })
})

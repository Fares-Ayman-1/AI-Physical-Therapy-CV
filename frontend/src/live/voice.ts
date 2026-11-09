// Spoken feedback with the browser's own voices (Web Speech API). Works offline on most phones.
import type { Lang } from '../i18n/config'

export type VoiceSpeed = 'slow' | 'normal' | 'fast'

const RATE: Record<VoiceSpeed, number> = { slow: 0.85, normal: 1, fast: 1.15 }
const LOCALE: Record<Lang, string> = { en: 'en-GB', ar: 'ar-EG' }

export const canSpeak = () => typeof window !== 'undefined' && 'speechSynthesis' in window

export function speak(text: string, lang: Lang, speed: VoiceSpeed = 'normal') {
  if (!canSpeak() || !text) return
  const synth = window.speechSynthesis
  synth.cancel() // the newest message wins; never queue old corrections
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = LOCALE[lang]
  utterance.rate = RATE[speed]
  const voice = synth.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang))
  if (voice) utterance.voice = voice
  synth.speak(utterance)
}

export function stopSpeaking() {
  if (canSpeak()) window.speechSynthesis.cancel()
}

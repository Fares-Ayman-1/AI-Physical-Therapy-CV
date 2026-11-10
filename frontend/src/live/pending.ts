// A finished session waits here until the server has it, so a lost connection never loses the work. It holds
// numbers only (no video, no names). Sending it twice is safe: the server saves a client_id once.
import { saveSession } from '../api/patient'
import type { SessionIn, SessionReport } from '../api/patient'

const KEY = 'ai-pt.pending-session'

export function keepPending(body: SessionIn) {
  try {
    localStorage.setItem(KEY, JSON.stringify(body))
  } catch {
    // storage full or blocked: the session is still sent now, it just cannot wait for a retry later
  }
}

export function pending(): SessionIn | null {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as SessionIn) : null
  } catch {
    return null
  }
}

export function clearPending(clientId: string) {
  try {
    if (pending()?.client_id === clientId) localStorage.removeItem(KEY)
  } catch {
    // nothing to clear
  }
}

/** Forgets a waiting session (on sign-out: a shared phone must not keep someone else's numbers). */
export function forgetPending() {
  try {
    localStorage.removeItem(KEY)
  } catch {
    // nothing to forget
  }
}

/** Sends the session and forgets it once the server has it. */
export async function send(body: SessionIn): Promise<SessionReport> {
  keepPending(body)
  const report = await saveSession(body)
  clearPending(body.client_id)
  return report
}

/** Sends a session left over from an earlier visit (called when Today opens). True when one was sent. */
export async function sendLeftover(): Promise<boolean> {
  const body = pending()
  if (!body) return false
  try {
    await send(body)
    return true
  } catch (e) {
    // The server will never take it (e.g. the plan changed): drop it instead of retrying forever. A lost
    // login or a busy server is different: it waits for the next try.
    const status = (e as { status?: number }).status ?? 0
    if ([400, 404, 409, 422].includes(status)) clearPending(body.client_id)
    return false
  }
}

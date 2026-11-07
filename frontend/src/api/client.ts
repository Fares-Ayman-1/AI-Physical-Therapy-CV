// The one way to call /api/v1. Every API error has the shape {"error": {"code", "message", "details"}}.
//
// Login handling: the access token lives only in memory (this module). The refresh token is an HttpOnly
// cookie that page scripts cannot read. When a call gets 401, the client asks for a new access token once
// (one request at a time, also across browser tabs) and repeats the call.
import type { Session } from './types'

export const API = '/api/v1'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

let accessToken: string | null = null
let refreshing: Promise<Session | null> | null = null
const sessionEndedListeners = new Set<() => void>()

export const tokens = {
  set(token: string | null) {
    accessToken = token
  },
  get: () => accessToken,
}

/** Called when the login cannot be renewed (the refresh cookie is gone, expired or revoked). */
export function onSessionEnded(listener: () => void): () => void {
  sessionEndedListeners.add(listener)
  return () => sessionEndedListeners.delete(listener)
}

type Options = {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  /** Send the access token and renew it on 401. False for sign-in and the other public auth calls. */
  auth?: boolean
  signal?: AbortSignal
  fetcher?: typeof fetch
}

async function send(path: string, { method = 'GET', body, auth = true, signal, fetcher = fetch }: Options) {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`
  try {
    return await fetcher(`${API}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'same-origin',
      signal,
    })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiError(0, 'network_error', 'The server cannot be reached.')
  }
}

async function read<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    const e = body?.error
    throw new ApiError(res.status, e?.code ?? 'error', e?.message ?? res.statusText, e?.details)
  }
  return body as T
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const res = await send(path, options)
  if (res.status === 401 && options.auth !== false) {
    const session = await refreshSession(options.fetcher)
    if (session) return read<T>(await send(path, options))
    sessionEndedListeners.forEach((listener) => listener())
  }
  return read<T>(res)
}

export const apiGet = <T>(path: string, fetcher?: typeof fetch) => api<T>(path, { fetcher })

/**
 * Renew the access token from the refresh cookie. Returns null when there is no valid login.
 * Calls are shared while one is running, and serialised across tabs with the Web Locks API: the server
 * rotates the refresh token on every use and treats a reused one as theft, so two tabs must not refresh
 * with the same cookie at the same time.
 */
export function refreshSession(fetcher?: typeof fetch): Promise<Session | null> {
  refreshing ??= (async () => {
    const run = async () => {
      try {
        const session = await read<Session>(await send('/auth/refresh', { method: 'POST', auth: false, fetcher }))
        accessToken = session.access_token
        return session
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          accessToken = null
          return null
        }
        throw e
      }
    }
    const locks = typeof navigator !== 'undefined' ? navigator.locks : undefined
    return locks ? locks.request('ai-pt-refresh', run) : run()
  })().finally(() => {
    refreshing = null
  })
  return refreshing
}

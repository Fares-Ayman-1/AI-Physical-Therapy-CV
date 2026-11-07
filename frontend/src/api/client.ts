// A small fetch wrapper for /api/v1. Every API error has the shape {"error": {"code", "message", "details"}}.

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

export async function apiGet<T>(path: string, fetcher: typeof fetch = fetch): Promise<T> {
  let res: Response
  try {
    res = await fetcher(`${API}${path}`, { headers: { Accept: 'application/json' } })
  } catch {
    throw new ApiError(0, 'network_error', 'The server cannot be reached.')
  }
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    const e = body?.error
    throw new ApiError(res.status, e?.code ?? 'error', e?.message ?? res.statusText, e?.details)
  }
  return body as T
}

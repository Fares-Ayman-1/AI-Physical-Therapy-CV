import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, ApiError, apiGet, onSessionEnded, refreshSession, tokens } from './client'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const session = (token: string) => ({ access_token: token, token_type: 'bearer', expires_in: 900, user: { id: '1' } })
const unauthorised = (code: string) => json(401, { error: { code, message: 'x' } })

afterEach(() => tokens.set(null))

describe('api', () => {
  it('returns the JSON body on success', async () => {
    const fetcher = vi.fn().mockResolvedValue(json(200, { status: 'ok' }))
    expect(await apiGet('/health', fetcher)).toEqual({ status: 'ok' })
    expect(fetcher).toHaveBeenCalledWith('/api/v1/health', expect.objectContaining({ method: 'GET' }))
  })

  it('turns the error format into an ApiError', async () => {
    const fetcher = vi.fn().mockResolvedValue(json(404, { error: { code: 'not_found', message: 'Not found.' } }))
    await expect(api('/patients/x', { auth: false, fetcher })).rejects.toMatchObject({ status: 404, code: 'not_found' })
  })

  it('reports a network failure as network_error', async () => {
    const fetcher = vi.fn().mockRejectedValue(new TypeError('failed'))
    const error = (await apiGet('/health', fetcher).catch((e: unknown) => e)) as ApiError
    expect(error).toBeInstanceOf(ApiError)
    expect(error.code).toBe('network_error')
  })

  it('sends the access token and the JSON body', async () => {
    tokens.set('abc')
    const fetcher = vi.fn().mockResolvedValue(json(201, { id: 'n1' }))
    await api('/patients', { method: 'POST', body: { full_name: 'A' }, fetcher })
    const [, init] = fetcher.mock.calls[0]
    expect(init.headers.Authorization).toBe('Bearer abc')
    expect(init.body).toBe('{"full_name":"A"}')
  })

  it('renews the token once on 401 and repeats the call', async () => {
    tokens.set('old')
    const fetcher = vi.fn()
      .mockResolvedValueOnce(unauthorised('not_authenticated'))
      .mockResolvedValueOnce(json(200, session('new')))
      .mockResolvedValueOnce(json(200, { ok: true }))
    expect(await api('/me', { fetcher })).toEqual({ ok: true })
    expect(fetcher.mock.calls[1][0]).toBe('/api/v1/auth/refresh')
    expect(fetcher.mock.calls[2][1].headers.Authorization).toBe('Bearer new')
  })

  it('tells the app when the login cannot be renewed', async () => {
    const ended = vi.fn()
    const stop = onSessionEnded(ended)
    const fetcher = vi.fn()
      .mockResolvedValueOnce(unauthorised('not_authenticated'))
      .mockResolvedValueOnce(unauthorised('token_reused'))
    await expect(api('/me', { fetcher })).rejects.toMatchObject({ status: 401 })
    expect(ended).toHaveBeenCalledOnce()
    stop()
  })

  it('shares one refresh between calls made at the same time', async () => {
    const fetcher = vi.fn().mockResolvedValue(json(200, session('t1')))
    const [a, b] = await Promise.all([refreshSession(fetcher), refreshSession(fetcher)])
    expect(a).toBe(b)
    expect(fetcher).toHaveBeenCalledOnce()
    expect(tokens.get()).toBe('t1')
  })

  it('does not try to renew for the public auth calls', async () => {
    const fetcher = vi.fn().mockResolvedValue(unauthorised('invalid_credentials'))
    await expect(api('/auth/login', { method: 'POST', body: {}, auth: false, fetcher })).rejects.toMatchObject({
      code: 'invalid_credentials',
    })
    expect(fetcher).toHaveBeenCalledOnce()
  })
})

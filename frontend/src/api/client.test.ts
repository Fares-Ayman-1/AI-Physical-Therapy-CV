import { describe, expect, it } from 'vitest'

import { ApiError, apiGet } from './client'

function fakeFetch(status: number, body: unknown): typeof fetch {
  return async () => new Response(JSON.stringify(body), { status })
}

describe('apiGet', () => {
  it('returns the JSON body', async () => {
    expect(await apiGet('/health', fakeFetch(200, { status: 'ok' }))).toEqual({ status: 'ok' })
  })

  it('turns the API error format into an ApiError', async () => {
    const err = await apiGet('/x', fakeFetch(404, { error: { code: 'not_found', message: 'No such API endpoint.' } }))
      .catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 404, code: 'not_found', message: 'No such API endpoint.' })
  })

  it('reports a network failure', async () => {
    const down: typeof fetch = async () => {
      throw new TypeError('Failed to fetch')
    }
    await expect(apiGet('/health', down)).rejects.toMatchObject({ code: 'network_error' })
  })
})

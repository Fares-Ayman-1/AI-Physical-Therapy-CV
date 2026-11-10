// The one-time token of an e-mail link (#token=..., after the hash so that it never reaches the server or its
// access logs; ?token=... from older links still works). It is taken out of the address bar at once, so it does
// not stay in the browser history or in a screenshot, and kept in the page's history state, which survives a
// reload and the language switch.
import { useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

const SHAPE = /^[\w-]{20,200}$/

export function useLinkToken(): string | null {
  const location = useLocation()
  const navigate = useNavigate()
  const fromUrl =
    new URLSearchParams(location.hash.replace(/^#/, '')).get('token') ?? new URLSearchParams(location.search).get('token')
  const saved = (location.state as { token?: string } | null)?.token
  const token = fromUrl ?? saved ?? null

  useEffect(() => {
    if (!fromUrl) return
    const state = { ...((location.state as object | null) ?? {}), token: fromUrl }
    navigate({ pathname: location.pathname, search: '', hash: '' }, { replace: true, state })
  }, [fromUrl, location.pathname, location.state, navigate])

  return token && SHAPE.test(token) ? token : null
}

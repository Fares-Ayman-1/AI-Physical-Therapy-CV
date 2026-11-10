// Who is signed in. On start-up the login is restored from the refresh cookie (POST /auth/refresh), so a
// page reload keeps the user signed in although the access token is only kept in memory.
import { useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useCallback, useEffect, useMemo, useState } from 'react'

import { api, onSessionEnded, refreshSession, tokens } from '../api/client'
import type { Role, Session, User } from '../api/types'
import { forgetPending, sendLeftover } from '../live/pending'
import { AuthContext } from './context'

type AuthState =
  | { status: 'loading'; user: null }
  | { status: 'signedOut'; user: null; ended?: boolean }
  | { status: 'signedIn'; user: User }

export type AuthContextValue = AuthState & {
  signIn: (email: string, password: string, role: Role) => Promise<User>
  /** Use a session the API returned (accept invitation also signs the patient in). */
  startSession: (session: Session) => User
  updateUser: (user: User) => void
  signOut: () => Promise<void>
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading', user: null })
  const queryClient = useQueryClient()

  useEffect(() => {
    let active = true
    refreshSession()
      .then((session) => {
        if (active) setState(session ? { status: 'signedIn', user: session.user } : { status: 'signedOut', user: null })
      })
      .catch(() => active && setState({ status: 'signedOut', user: null }))
    const stop = onSessionEnded(() => {
      queryClient.clear()
      setState({ status: 'signedOut', user: null, ended: true })
    })
    return () => {
      active = false
      stop()
    }
  }, [queryClient])

  const startSession = useCallback((session: Session) => {
    tokens.set(session.access_token)
    setState({ status: 'signedIn', user: session.user })
    return session.user
  }, [])

  const signIn = useCallback(
    async (email: string, password: string, role: Role) =>
      startSession(await api<Session>('/auth/login', { method: 'POST', body: { email, password, role }, auth: false })),
    [startSession],
  )

  const signOut = useCallback(async () => {
    try {
      // a session still waiting to be saved goes now, while the login is valid; then it leaves this device
      await sendLeftover().catch(() => false)
      forgetPending()
      await api('/auth/logout', { method: 'POST', auth: false })
    } finally {
      tokens.set(null)
      queryClient.clear()
      setState({ status: 'signedOut', user: null })
    }
  }, [queryClient])

  const updateUser = useCallback((user: User) => setState({ status: 'signedIn', user }), [])

  const value = useMemo(
    () => ({ ...state, signIn, startSession, updateUser, signOut }),
    [state, signIn, startSession, updateUser, signOut],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

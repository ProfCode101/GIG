import { useEffect, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { ApiError } from '../../shared/api/apiClient'
import { clearAccessToken, getAccessToken, subscribeToAccessToken } from '../../shared/api/authToken'
import { getCurrentAccount } from './api'
import { AuthContext } from './hooks'
import type { AccountSession } from './types'

export function AuthProvider({ children }: { children: ReactNode }) {
  const token = useSyncExternalStore(subscribeToAccessToken, getAccessToken, () => null)
  const [loaded, setLoaded] = useState<{ token: string; session: AccountSession } | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!token) return

    const request = new AbortController()
    void getCurrentAccount(token, request.signal)
      .then((account) => {
        if (!request.signal.aborted) setLoaded({ token, session: { status: 'authenticated', account } })
      })
      .catch((error: unknown) => {
        if (request.signal.aborted) return
        if (error instanceof ApiError && error.status === 401) {
          if (getAccessToken() === token) clearAccessToken()
          return
        }
        setLoaded({ token, session: { status: 'error' } })
      })

    return () => request.abort()
  }, [attempt, token])

  const session: AccountSession = !token
    ? { status: 'signed_out' }
    : loaded?.token === token ? loaded.session : { status: 'loading' }

  return (
    <AuthContext.Provider value={{ session, refreshAccount: () => setAttempt((value) => value + 1) }}>
      {children}
    </AuthContext.Provider>
  )
}

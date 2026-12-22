/*
 * "Am I an admin, and am I verified?" for the signed-in user, loaded once per login token and
 * shared by the header link, the admin pages and the sign-in redirect.
 */
import { useEffect, useSyncExternalStore } from 'react'
import { getAccessToken } from '../../shared/api/authToken'
import { useAccountSession } from '../auth'
import { getMyAccess } from './api'
import type { MyAccess } from './types'

export type AccessState =
  | { status: 'signed_out' }
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'ready'; access: MyAccess }

let current: { token: string; state: AccessState } | null = null
let inFlight: string | null = null
const listeners = new Set<() => void>()

function publish(token: string, state: AccessState) {
  current = { token, state }
  listeners.forEach((listener) => listener())
}

function load(token: string) {
  if (inFlight === token) return
  inFlight = token
  getMyAccess()
    .then((access) => publish(token, { status: 'ready', access }))
    .catch(() => publish(token, { status: 'error' }))
    .finally(() => {
      if (inFlight === token) inFlight = null
    })
}

/** Load the access info again, e.g. after an admin decision or a new document submission. */
export function refreshMyAccess() {
  const token = getAccessToken()
  if (token) load(token)
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function useMyAccess(): AccessState {
  const { session } = useAccountSession()
  const token = session.status === 'authenticated' ? getAccessToken() : null
  const snapshot = useSyncExternalStore(subscribe, () => current)

  useEffect(() => {
    if (token && snapshot?.token !== token) load(token)
  }, [token, snapshot?.token])

  if (session.status === 'signed_out') return { status: 'signed_out' }
  if (!token) return { status: 'loading' }
  return snapshot?.token === token ? snapshot.state : { status: 'loading' }
}

const sessionKey = 'gig.accessToken'

export function saveAccessToken(token: string) {
  window.sessionStorage.setItem(sessionKey, token)
}

export async function apiRequest<T>(path: string, options: RequestInit = {}, authenticated = true): Promise<T> {
  const token = authenticated ? window.sessionStorage.getItem(sessionKey) : null
  if (authenticated && !token) throw new Error('Sign in to continue verification.')

  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(`/api${path}`, { ...options, headers, cache: 'no-store' })
  if (response.status === 401 && authenticated) {
    if (window.sessionStorage.getItem(sessionKey) === token) window.sessionStorage.removeItem(sessionKey)
    throw new Error('Your sign-in session expired. Sign in again to continue.')
  }

  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const message = payload?.detail ?? payload?.message
    throw new Error(typeof message === 'string' ? message : `Request failed (HTTP ${response.status}).`)
  }
  if (!payload) throw new Error('The API returned an empty or invalid response.')
  return payload as T
}

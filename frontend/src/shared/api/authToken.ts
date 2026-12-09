/*
 * Where the login token lives in the browser. The sign-in screen should call
 * setAccessToken(reply.access_token) after POST /auth/login, and clearAccessToken() on logout.
 * apiClient attaches the token to every request.
 */

const storageKey = 'gig.accessToken'

export function getAccessToken(): string | null {
  try {
    return window.localStorage.getItem(storageKey)
  } catch {
    return null
  }
}

export function setAccessToken(token: string) {
  window.localStorage.setItem(storageKey, token)
  window.dispatchEvent(new Event(tokenChangeEvent))
}

export function clearAccessToken() {
  window.localStorage.removeItem(storageKey)
  window.dispatchEvent(new Event(tokenChangeEvent))
}

const tokenChangeEvent = 'gig:access-token-change'

export function subscribeToAccessToken(listener: () => void) {
  function handleStorage(event: StorageEvent) {
    if (event.key === storageKey || event.key === null) listener()
  }

  window.addEventListener(tokenChangeEvent, listener)
  window.addEventListener('storage', handleStorage)
  return () => {
    window.removeEventListener(tokenChangeEvent, listener)
    window.removeEventListener('storage', handleStorage)
  }
}

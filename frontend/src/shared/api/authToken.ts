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
}

export function clearAccessToken() {
  window.localStorage.removeItem(storageKey)
}

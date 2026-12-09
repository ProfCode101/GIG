const storageKey = 'gig-access-token'

export function getAccessToken(): string | null {
  return window.sessionStorage.getItem(storageKey)
}

export function setAccessToken(token: string): void {
  window.sessionStorage.setItem(storageKey, token)
}

export function clearAccessToken(): void {
  window.sessionStorage.removeItem(storageKey)
}

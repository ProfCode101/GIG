/*
 * [rabeya] Registration continues straight to the ID check.
 * Between the register form and the email code, the new account's password is kept in this page's
 * memory only (never in storage, never in the URL or history), so the member is signed in right after
 * confirming their email and can upload their ID without signing in first. Used once, then forgotten.
 */
import { login, saveAccessToken } from './api'

const keepForMs = 30 * 60 * 1000

let pending: { email: string; password: string; expiresAt: number } | null = null

export function rememberNewAccount(email: string, password: string) {
  pending = { email: email.trim().toLowerCase(), password, expiresAt: Date.now() + keepForMs }
}

/** Sign the just-verified account in. Returns false when the details are gone (e.g. page reloaded). */
export async function signInNewAccount(email: string): Promise<boolean> {
  const details = pending
  pending = null
  if (!details || details.email !== email.trim().toLowerCase() || Date.now() > details.expiresAt) return false
  try {
    const result = await login(details.email, details.password)
    saveAccessToken(result.access_token)
    return true
  } catch {
    return false
  }
}

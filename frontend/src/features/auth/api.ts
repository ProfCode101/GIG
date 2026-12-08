import type { RequestResetResult, VerifyResetCodeResult } from './types'

/*
 * Demo password-reset service.
 * The backend's reset endpoints (/auth/password/*) are phone-based for now, while this flow is
 * email-only, so these functions simulate the server. Swap their bodies for real requests
 * once email reset endpoints exist; the pages only depend on these signatures.
 */

export const demoResetAccount = 'alex.morgan@gig.test'
export const demoResetCode = '482290'
export const demoExpiredCode = '000000'

const codeLifetimeSeconds = 5 * 60
/** Matches the backend's `otp_max_attempts` setting: wrong tries allowed per code. */
export const maxCodeAttempts = 5

// Wrong attempts per email for the code that is currently active.
const wrongAttempts = new Map<string, number>()

function simulateLatency() {
  return new Promise((resolve) => window.setTimeout(resolve, 600))
}

export async function requestPasswordReset(email: string): Promise<RequestResetResult> {
  await simulateLatency()

  if (email.trim().toLowerCase() !== demoResetAccount) {
    return { status: 'not_found' }
  }

  wrongAttempts.delete(email.trim().toLowerCase()) // a new code starts with fresh attempts
  return { status: 'sent', expiresInSeconds: codeLifetimeSeconds }
}

export async function verifyResetCode(email: string, code: string): Promise<VerifyResetCodeResult> {
  await simulateLatency()
  const key = email.trim().toLowerCase()
  const used = wrongAttempts.get(key) ?? 0

  if (used >= maxCodeAttempts) return { status: 'too_many_attempts' }
  if (code === demoExpiredCode) return { status: 'expired' }

  if (code !== demoResetCode) {
    wrongAttempts.set(key, used + 1)
    const attemptsLeft = maxCodeAttempts - used - 1
    return attemptsLeft > 0 ? { status: 'invalid', attemptsLeft } : { status: 'too_many_attempts' }
  }

  wrongAttempts.delete(key)
  return { status: 'verified', resetToken: crypto.randomUUID() }
}

export async function resetPassword(_resetToken: string, _newPassword: string): Promise<void> {
  await simulateLatency()
}

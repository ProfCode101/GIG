import { ApiError, apiPost, errorMessage } from '../../shared/api/apiClient'
import type { RequestResetResult, ResetPasswordResult, VerifyResetCodeResult } from './types'

/** Matches the backend's `otp_max_attempts` setting: wrong tries allowed per code. */
export const maxCodeAttempts = 5

type OtpSentResponse = { message: string; expires_in: number; resend_after: number }
type ResetTokenResponse = { reset_token: string; expires_in: number }

export async function requestPasswordReset(email: string): Promise<RequestResetResult> {
  try {
    const reply = await apiPost<OtpSentResponse>('/auth/password/email/forgot', { email })
    return { status: 'sent', expiresInSeconds: reply.expires_in, resendAfterSeconds: reply.resend_after }
  } catch (error) {
    if (error instanceof ApiError && error.code === 'account_not_found') return { status: 'not_found' }
    if (error instanceof ApiError && error.status === 429) {
      return { status: 'rate_limited', message: error.message }
    }
    return { status: 'error', message: errorMessage(error) }
  }
}

export async function verifyResetCode(email: string, code: string): Promise<VerifyResetCodeResult> {
  try {
    const reply = await apiPost<ResetTokenResponse>('/auth/password/email/verify-otp', { email, code })
    return { status: 'verified', resetToken: reply.reset_token }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.code === 'otp_expired') return { status: 'expired' }
      if (error.code === 'otp_too_many_attempts') return { status: 'too_many_attempts' }
      if (error.code === 'otp_invalid') return { status: 'invalid', attemptsLeft: error.attemptsLeft ?? null }
    }
    return { status: 'error', message: errorMessage(error) }
  }
}

export async function resetPassword(resetToken: string, newPassword: string): Promise<ResetPasswordResult> {
  try {
    await apiPost('/auth/password/reset', { reset_token: resetToken, new_password: newPassword })
    return { status: 'done' }
  } catch (error) {
    if (error instanceof ApiError && error.status === 400) {
      return { status: 'invalid_token', message: error.message }
    }
    return { status: 'error', message: errorMessage(error) }
  }
}

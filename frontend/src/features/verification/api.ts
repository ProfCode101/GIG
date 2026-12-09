import type { AnalyzedCard, FaceCheckResult, VerificationStatusResponse } from './types'
import { ApiError, apiPost, errorMessage } from '../../shared/api/apiClient'
import type { SendCodeResult, VerifyEmailResult } from './types'



//TODO: integrate nid,face verification,verifaction status api

type OtpSentResponse = { message: string; expires_in: number; resend_after: number }

export async function sendEmailVerificationCode(email: string): Promise<SendCodeResult> {
  try {
    const reply = await apiPost<OtpSentResponse>('/auth/email/send-otp', { email })
    return { status: 'sent', expiresInSeconds: reply.expires_in, resendAfterSeconds: reply.resend_after }
  } catch (error) {
    if (error instanceof ApiError && error.status === 429) {
      return { status: 'rate_limited', message: error.message, retryAfterSeconds: error.retryAfterSeconds ?? null }
    }
    return { status: 'error', message: errorMessage(error) }
  }
}

export async function verifyEmailCode(email: string, code: string): Promise<VerifyEmailResult> {
  try {
    await apiPost('/auth/email/verify-otp', { email, code })
    return { status: 'verified' }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.code === 'otp_expired') return { status: 'expired' }
      if (error.code === 'otp_too_many_attempts') return { status: 'too_many_attempts' }
      if (error.code === 'otp_invalid') return { status: 'invalid', attemptsLeft: error.attemptsLeft ?? null }
    }
    return { status: 'error', message: errorMessage(error) }
  }
}
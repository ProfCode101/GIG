import { ApiError, apiGet, apiPost, apiPostForm, errorMessage } from '../../shared/api/apiClient'
import type { AnalyzedCard, FaceCheckResult, VerificationStatusResponse } from './types'
import type { SendCodeResult, VerifyEmailResult } from './types'

type OtpSentResponse = { message: string; expires_in: number; resend_after: number }

export function analyzeNationalId(image: File, signal?: AbortSignal): Promise<AnalyzedCard> {
  const body = new FormData()
  body.append('image', image)
  return apiPostForm('/verification/analyze', body, signal)
}

export async function submitFaceCheck(
  submissionId: string,
  photo: Blob,
  passed: boolean,
  signal?: AbortSignal,
): Promise<FaceCheckResult> {
  const body = new FormData()
  body.append('submission_id', submissionId)
  body.append('photo', photo, 'face-check.jpg')
  const result = await apiPostForm<FaceCheckResult>('/verification/face_check', body, signal)
  if (!result.matched) {
    throw new ApiError(422, 'The photo did not match your ID portrait. Try again with a clear, straight-on photo.')
  }

  await apiPost('/verification/liveliness', {
    submission_id: submissionId,
    face_revision: result.face_revision,
    passed,
  }, signal)
  return result
}

export function getVerificationStatus(signal?: AbortSignal): Promise<VerificationStatusResponse> {
  return apiGet('/verification/status', signal)
}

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
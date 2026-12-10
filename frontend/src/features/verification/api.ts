import { ApiError, apiGet, apiPost, apiPostForm, errorMessage } from '../../shared/api/apiClient'
import type { SendCodeResult } from '../auth/types';
import type { AnalyzedCard, ConfirmNidRequest, FaceCheckResult, VerificationStatusResponse } from './types'

type OtpSentResponse = { message: string; expires_in: number; resend_after: number }

export function analyzeNationalId(image: File, signal?: AbortSignal): Promise<AnalyzedCard> {
  const body = new FormData()
  body.append('image', image)
  return apiPostForm('/verification/analyze', body, signal)
}

export function confirmNid(details: ConfirmNidRequest, signal?: AbortSignal) {
  return apiPost<{ submission_id: string }>('/verification/confirm_nid', details, signal)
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

export function getVerificationStatus(signal?: AbortSignal) {
  return apiGet<VerificationStatusResponse>('/verification/status', signal)
}

import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { AnalyzedCard, FaceCheckResult, VerificationStatusResponse } from './types'

export function analyzeNationalId(image: File, signal?: AbortSignal) {
  const body = new FormData()
  body.set('image', image)
  return apiPost<AnalyzedCard>('/verification/analyze', body, signal)
}

export async function submitFaceCheck(submissionId: string, photo: Blob, passed: boolean, signal?: AbortSignal) {
  const body = new FormData()
  body.set('submission_id', submissionId)
  body.set('photo', photo, 'selfie.jpg')

  const result = await apiPost<FaceCheckResult>('/verification/face_check', body, signal)
  if (result.matched) {
    await apiPost<{ passed: boolean }>('/verification/liveliness', {
      submission_id: submissionId,
      face_revision: result.face_revision,
      passed,
    }, signal)
  }
}

export function getVerificationStatus(signal?: AbortSignal) {
  return apiGet<VerificationStatusResponse>('/verification/status', signal)
}

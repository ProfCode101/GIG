import { apiRequest } from '../../shared/api/apiClient'
import type { AnalyzedCard, FaceCheckResult, VerificationStatusResponse } from './types'

export function analyzeNationalId(image: File, signal?: AbortSignal) {
  const body = new FormData()
  body.set('image', image)
  return apiRequest<AnalyzedCard>('/verification/analyze', { method: 'POST', body, signal })
}

export async function submitFaceCheck(submissionId: string, photo: Blob, passed: boolean, signal?: AbortSignal) {
  const body = new FormData()
  body.set('submission_id', submissionId)
  body.set('photo', photo, 'selfie.jpg')

  const result = await apiRequest<FaceCheckResult>('/verification/face_check', { method: 'POST', body, signal })
  if (result.matched) {
    await apiRequest<{ passed: boolean }>('/verification/liveliness', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ submission_id: submissionId, face_revision: result.face_revision, passed }),
      signal,
    })
  }
}

export function getVerificationStatus(signal?: AbortSignal) {
  return apiRequest<VerificationStatusResponse>('/verification/status', { signal })
}

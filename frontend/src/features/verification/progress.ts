import type { VerificationStatusResponse } from './types'

export const verificationPaths = {
  email: '/verification',
  nationalId: '/verification/national-id',
  review: '/verification/national-id/review',
  faceCheck: '/verification/face-check',
  status: '/verification/status',
} as const

export function getVerificationDestination(
  path: string,
  status: VerificationStatusResponse,
  hasReview: boolean,
  replacingId: boolean,
) {
  const routes = verificationPaths
  if (status.status === 'succeeded' || path === routes.status) return routes.status
  if (!status.email_verified) return routes.email
  if (status.face_matched === true && status.liveliness_passed === true) return routes.status
  if (path === routes.nationalId && replacingId) return routes.nationalId
  const hasAnalyzedId = status.nid_status === 'ocr_only' && Boolean(status.submission_id)
  if (status.status === 'failed' && !(path === routes.faceCheck && hasAnalyzedId && status.nid_confirmed)) return routes.status
  if (!hasAnalyzedId) return routes.nationalId
  if (hasReview && (!status.nid_confirmed || path === routes.review)) return routes.review
  if (!status.nid_confirmed) return routes.nationalId

  return routes.faceCheck
}

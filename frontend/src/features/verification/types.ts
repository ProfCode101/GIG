export type NationalIdDraft = {
  front: File | null
  back: File | null
}

export type VerificationStatus = 'pending' | 'verified'

export type FaceCheckPhase = 'idle' | 'straight' | 'move' | 'complete'

export type FaceBounds = {
  frameWidth: number
  frameHeight: number
  x: number
  y: number
  width: number
  height: number
}

export type FacePose = { yaw: number; pitch: number }

export type AnalyzedCard = {
  submission_id: string
  nid_number: string
  full_name: string | null
  date_of_birth: string | null
  father_name: string | null
  mother_name: string | null
  ocr_text: string
}

export type FaceCheckResult = {
  matched: boolean
  score: number
  face_revision: number
}

export type VerificationStatusResponse = {
  submission_id: string | null
  phone_verified: boolean
  nid_status: 'not_submitted' | 'ocr_only'
  face_matched: boolean | null
  liveliness_passed: boolean | null
  demo_verified: boolean
  account_verified: boolean
}
export type SendCodeResult =
  | { status: 'sent'; expiresInSeconds: number; resendAfterSeconds: number }
  | { status: 'rate_limited'; message: string; retryAfterSeconds: number | null }
  | { status: 'error'; message: string }

export type VerifyEmailResult =
  | { status: 'verified' }
  | { status: 'invalid'; attemptsLeft: number | null }
  | { status: 'expired' }
  | { status: 'too_many_attempts' }
  | { status: 'error'; message: string }

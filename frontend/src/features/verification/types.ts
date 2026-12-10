export type NationalIdDraft = {
  front: File | null
}

export type VerificationStatus = 'pending' | 'failed' | 'succeeded'

export type VerificationFailure = 'invalid_nid' | 'face_mismatch' | 'liveliness_failed'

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

export type ConfirmNidRequest = {
  submission_id: string
  nid_number: string
  full_name: string
  date_of_birth: string
  father_name: string | null
  mother_name: string | null
}

export type FaceCheckResult = {
  matched: boolean
  score: number
  face_revision: number
}

export type VerificationStatusResponse = {
  submission_id: string | null
  email_verified: boolean
  nid_status: 'not_submitted' | 'ocr_only' | 'invalid'
  nid_confirmed: boolean
  face_matched: boolean | null
  liveliness_passed: boolean | null
  demo_verified: boolean
  account_verified: boolean
  status: VerificationStatus
  fail_reasons: VerificationFailure[]
}

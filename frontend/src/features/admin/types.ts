export type VerificationStatus = 'not_submitted' | 'pending' | 'verified' | 'rejected'

export type RejectionReason =
  | 'blurry_document'
  | 'face_mismatch'
  | 'document_expired'
  | 'name_mismatch'
  | 'suspected_fraud'
  | 'other'

export type LatestRequest = {
  id: string
  status: 'pending' | 'verified' | 'rejected'
  submitted_at: string
  reviewed_at: string | null
  rejection_reason_code: RejectionReason | null
  rejection_note: string | null
}

/** GET /admin/me — works for every signed-in user. */
export type MyAccess = {
  is_admin: boolean
  verification_status: VerificationStatus
  latest_request: LatestRequest | null
}

export type QueueItem = {
  user_id: string
  full_name: string
  email: string | null
  phone: string | null
  roles: string[]
  registered_at: string
  verification_status: VerificationStatus
  request_id: string | null
  submitted_at: string | null
  reviewed_at: string | null
  face_match_score: number | null
  face_match_result: string | null
  flag_duplicate: boolean
  rejection_reason_code: RejectionReason | null
}

export type QueueResponse = {
  items: QueueItem[]
  total: number
  limit: number
  offset: number
  counts: Record<VerificationStatus, number>
}

export type NidDetails = {
  nid_number: string
  full_name: string
  date_of_birth: string | null
  father_name: string | null
  mother_name: string | null
}

export type RequestDetail = QueueItem & {
  account_status: string
  email_verified_at: string | null
  rejection_note: string | null
  earlier_submissions: number
  duplicate_of_name: string | null
  nid: NidDetails | null
  document_image: string | null
  selfie_image: string | null
  can_decide: boolean
}

export type RejectBody = {
  reason_code: RejectionReason
  note?: string
}

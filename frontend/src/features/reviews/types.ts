export type ReviewRole = 'client' | 'worker'

/** A review I wrote. I always see it, even while it is hidden (double-blind). */
export type MyReview = {
  id: string
  job_id: string
  rating: number
  comment: string | null
  tags: string[]
  created_at: string
  visible_at: string | null
  is_visible: boolean
}

/** The other person's review, once both reviews are public. */
export type TheirReview = {
  id: string
  reviewer_name: string
  rating: number
  comment: string | null
  tags: string[]
  posted_at: string
}

export type JobReviewState = {
  job_id: string
  job_title: string
  job_status: string
  my_role: ReviewRole
  counterpart_user_id: string | null
  counterpart_name: string | null
  can_review: boolean
  reason: string | null
  review_deadline: string | null
  they_reviewed: boolean
  my_review: MyReview | null
  their_review: TheirReview | null
}

export type ReviewTag = { code: string; label: string; is_positive: boolean }

export type ReviewDraft = { job_id: string; rating: number; comment: string | null; tags: string[] }

export type PendingReview = {
  job_id: string
  job_title: string
  my_role: ReviewRole
  counterpart_name: string | null
  released_at: string
}

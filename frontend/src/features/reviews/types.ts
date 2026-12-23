// These types mirror backend/app/modules/reviews/schemas.py

export type ReviewRole = 'worker' | 'client'

export type ReviewTag = {
  code: string
  label: string
  is_positive: boolean
}

export type NewReview = {
  job_id: string
  rating: number
  comment: string | null
  tags: string[]
}

/** A review I wrote. */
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

/** A review the other person wrote about me (only after both are revealed). */
export type PublicReview = {
  id: string
  reviewer_name: string
  rating: number
  comment: string | null
  tags: string[]
  posted_at: string
}

/** Everything the review screen of one task needs. */
export type JobReviewState = {
  job_id: string
  job_title: string
  job_status: string
  my_role: ReviewRole
  counterpart_user_id: string | null
  counterpart_name: string | null
  can_review: boolean
  reason: string | null
  my_review: MyReview | null
  their_review: PublicReview | null
}

export type PendingReview = {
  job_id: string
  job_title: string
  my_role: ReviewRole
  counterpart_name: string | null
  released_at: string
}

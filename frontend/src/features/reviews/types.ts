// TypeScript copies of backend/app/modules/reviews/schemas.py.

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

/** GET /reviews/jobs/{jobId}: everything the review page of one task needs. */
export type JobReviewState = {
  job_id: string
  job_title: string
  job_status: string
  my_role: ReviewRole
  counterpart_user_id: string | null
  counterpart_name: string | null
  can_review: boolean // show the form?
  reason: string | null // why not, e.g. "You have already reviewed this task"
  review_deadline: string | null
  they_reviewed: boolean // they reviewed me, but I cannot read it until I post mine
  my_review: MyReview | null
  their_review: TheirReview | null
}

/** A tag button in the form; is_positive picks green or red. */
export type ReviewTag = { code: string; label: string; is_positive: boolean }

/** The POST /reviews body (ReviewCreate in the backend). */
export type ReviewDraft = { job_id: string; rating: number; comment: string | null; tags: string[] }

/** One row of "Waiting for your review". */
export type PendingReview = {
  job_id: string
  job_title: string
  my_role: ReviewRole
  counterpart_name: string | null
  released_at: string
}

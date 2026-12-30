// TypeScript copies of backend/app/modules/public_profiles/schemas.py.

// One account can be both; the page shows one side at a time (?role=worker or ?role=client).
export type ProfileRole = 'worker' | 'client'

/** Average and star counts, e.g. stars["5"] = how many 5-star reviews. */
export type RatingSummary = {
  average: number | null
  count: number
  stars: Record<'5' | '4' | '3' | '2' | '1', number>
}

/** One visible review. reviewer_name is shortened by the backend ("Rahim U."). */
export type PublicReview = {
  id: string
  rating: number
  comment: string | null
  tags: string[]
  reviewer_name: string
  job_title: string
  posted_at: string
  /** The reviewed person's reply (once), or null. */
  reply: string | null
  replied_at: string | null
}

/** PATCH /reviews/{id}/reply reply (ReplyOut in the backend). */
export type ReviewReply = { id: string; reply: string; replied_at: string }

export type ReviewPage = { items: PublicReview[]; total: number; limit: number; offset: number }

/** Everything the page needs, from one request: GET /public-profiles/{id}. */
export type PublicProfile = {
  user_id: string
  full_name: string
  role: ProfileRole
  roles: ProfileRole[]
  verified: boolean
  member_since: string
  location: string | null
  bio: string
  skills: { id: number; name: string }[]
  rating: RatingSummary
  stats: { label: string; value: string }[]
  portfolio: { id: string; title: string; description: string | null; category: string | null; link: string | null }[]
  completed_tasks: { job_id: string; title: string; category: string | null; amount_taka: number; completed_at: string | null }[]
  completed_total: number
  reviews: ReviewPage
  is_me: boolean
}

export type ProfileRole = 'worker' | 'client'

export type RatingSummary = {
  average: number | null
  count: number
  stars: Record<'5' | '4' | '3' | '2' | '1', number>
}

export type PublicReview = {
  id: string
  rating: number
  comment: string | null
  tags: string[]
  reviewer_name: string
  job_title: string
  posted_at: string
}

export type ReviewPage = { items: PublicReview[]; total: number; limit: number; offset: number }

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

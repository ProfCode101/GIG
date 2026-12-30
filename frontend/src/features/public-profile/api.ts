// The backend calls of this feature: two reads, and replying to a review (Task 2).
import { apiGet, apiPatch } from '../../shared/api/apiClient'
import type { ProfileRole, PublicProfile, ReviewPage, ReviewReply } from './types'

/** GET /public-profiles/{id}[?role=]. Without a role the backend shows the worker side first. */
export function getPublicProfile(userId: string, role: ProfileRole | null, signal?: AbortSignal): Promise<PublicProfile> {
  const query = role ? `?role=${role}` : ''
  return apiGet(`/public-profiles/${encodeURIComponent(userId)}${query}`, signal)
}

/** GET /public-profiles/{id}/reviews: the next 10 reviews, starting after the ones already shown. */
export function getMoreReviews(userId: string, role: ProfileRole, offset: number, signal?: AbortSignal): Promise<ReviewPage> {
  const params = new URLSearchParams({ role, offset: String(offset), limit: '10' })
  return apiGet(`/public-profiles/${encodeURIComponent(userId)}/reviews?${params.toString()}`, signal)
}

/** PATCH /reviews/{id}/reply: answer a review about me, once. 403 not mine, 409 already replied. */
export function replyToReview(reviewId: string, reply: string): Promise<ReviewReply> {
  return apiPatch(`/reviews/${encodeURIComponent(reviewId)}/reply`, { reply })
}

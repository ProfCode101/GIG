// The two backend calls of this feature (both read only).
import { apiGet } from '../../shared/api/apiClient'
import type { ProfileRole, PublicProfile, ReviewPage } from './types'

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

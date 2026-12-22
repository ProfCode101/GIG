import { apiGet } from '../../shared/api/apiClient'
import type { ProfileRole, PublicProfile, ReviewPage } from './types'

export function getPublicProfile(userId: string, role: ProfileRole | null, signal?: AbortSignal): Promise<PublicProfile> {
  const query = role ? `?role=${role}` : ''
  return apiGet(`/public-profiles/${encodeURIComponent(userId)}${query}`, signal)
}

export function getMoreReviews(userId: string, role: ProfileRole, offset: number, signal?: AbortSignal): Promise<ReviewPage> {
  const params = new URLSearchParams({ role, offset: String(offset), limit: '10' })
  return apiGet(`/public-profiles/${encodeURIComponent(userId)}/reviews?${params.toString()}`, signal)
}

import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { JobReviewState, MyReview, PendingReview, ReviewDraft, ReviewRole, ReviewTag } from './types'

export function getJobReviewState(jobId: string, signal?: AbortSignal): Promise<JobReviewState> {
  return apiGet(`/reviews/jobs/${encodeURIComponent(jobId)}`, signal)
}

/** Tags for the person being reviewed: worker tags when a client reviews, client tags when a worker does. */
export function getReviewTags(role: ReviewRole, signal?: AbortSignal): Promise<{ items: ReviewTag[] }> {
  return apiGet(`/reviews/tags?role=${role}`, signal)
}

export function submitReview(draft: ReviewDraft): Promise<MyReview> {
  return apiPost('/reviews', draft)
}

export function getPendingReviews(signal?: AbortSignal): Promise<{ items: PendingReview[] }> {
  return apiGet('/reviews/pending', signal)
}

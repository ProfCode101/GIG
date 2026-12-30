// One function per backend endpoint of the reviews feature.
import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { JobReviewState, MyReview, PendingReview, ReviewDraft, ReviewRole, ReviewTag } from './types'

/** GET /reviews/jobs/{id}: can I review, my review, and theirs once revealed. 404 if not my task. */
export function getJobReviewState(jobId: string, signal?: AbortSignal): Promise<JobReviewState> {
  return apiGet(`/reviews/jobs/${encodeURIComponent(jobId)}`, signal)
}

/** Tags for the person being reviewed: worker tags when a client reviews, client tags when a worker does. */
export function getReviewTags(role: ReviewRole, signal?: AbortSignal): Promise<{ items: ReviewTag[] }> {
  return apiGet(`/reviews/tags?role=${role}`, signal)
}

/** POST /reviews. Errors come back with the backend's message (e.g. 409 "already reviewed"). */
export function submitReview(draft: ReviewDraft): Promise<MyReview> {
  return apiPost('/reviews', draft)
}

/** GET /reviews/pending: finished tasks I have not reviewed. */
export function getPendingReviews(signal?: AbortSignal): Promise<{ items: PendingReview[] }> {
  return apiGet('/reviews/pending', signal)
}

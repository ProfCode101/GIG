import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { JobReviewState, MyReview, NewReview, PendingReview, ReviewRole, ReviewTag } from './types'

/** Tags I can pick. `role` is the role of the person I am reviewing. */
export const getReviewTags = (role: ReviewRole, signal?: AbortSignal) =>
  apiGet<{ items: ReviewTag[] }>(`/reviews/tags?role=${role}`, signal)

/** Completed tasks I have not reviewed yet. */
export const getPendingReviews = (signal?: AbortSignal) =>
  apiGet<{ items: PendingReview[] }>('/reviews/pending', signal)

/** Can I review this task? Plus my review, and theirs once both are revealed. */
export const getJobReviewState = (jobId: string, signal?: AbortSignal) =>
  apiGet<JobReviewState>(`/reviews/jobs/${jobId}`, signal)

export const submitReview = (review: NewReview) => apiPost<MyReview>('/reviews', review)

// Hooks that load review data and submit reviews; the page and components only display it.
import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'
import { getJobReviewState, getPendingReviews, getReviewTags, submitReview } from './api'
import type { JobReviewState, PendingReview, ReviewDraft, ReviewTag } from './types'

/** The review screen of one task: its state, the tags to choose from, and submitting. */
export function useJobReview(jobId: string | undefined) {
  const [state, setState] = useState<JobReviewState | null>(null)
  const [tags, setTags] = useState<ReviewTag[]>([])
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [reloadKey, setReloadKey] = useState(0) // bump it to load everything again

  // Load the review state; if I can review, also load the tags for the form.
  useEffect(() => {
    if (!jobId) return // not signed in yet
    const request = new AbortController()
    getJobReviewState(jobId, request.signal)
      .then(async (next) => {
        setState(next)
        setError('')
        if (next.can_review) {
          // I review the other side: a client tags the worker, a worker tags the client.
          const other = next.my_role === 'client' ? 'worker' : 'client'
          setTags((await getReviewTags(other, request.signal)).items)
        }
      })
      .catch((cause: unknown) => !request.signal.aborted && setError(errorMessage(cause)))
    return () => request.abort()
  }, [jobId, reloadKey])

  // Send the review. Returns true on success so the caller could react; errors go to "error".
  const submit = useCallback(
    async (draft: Omit<ReviewDraft, 'job_id'>) => {
      if (!jobId) return false
      setSubmitting(true)
      setError('')
      try {
        await submitReview({ ...draft, job_id: jobId })
        setReloadKey((value) => value + 1) // show the saved review and whether it is public yet
        return true
      } catch (cause) {
        setError(errorMessage(cause))
        return false
      } finally {
        setSubmitting(false)
      }
    },
    [jobId],
  )

  const clearError = useCallback(() => setError(''), [])

  return { state, tags, error, submitting, submit, clearError }
}

/** Finished tasks I still need to review. */
export function usePendingReviews(enabled: boolean) {
  const [items, setItems] = useState<PendingReview[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!enabled) return
    const request = new AbortController()
    getPendingReviews(request.signal)
      .then((reply) => setItems(reply.items))
      .catch((cause: unknown) => !request.signal.aborted && setError(errorMessage(cause)))
    return () => request.abort()
  }, [enabled])

  return { items, error }
}

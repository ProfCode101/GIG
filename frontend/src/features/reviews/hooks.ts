import { useEffect, useRef, useState } from 'react'
import { ApiError, errorMessage } from '../../shared/api/apiClient'
import { getJobReviewState, getPendingReviews, getReviewTags } from './api'
import type { ReviewRole } from './types'

export type Loadable<T> =
  | { status: 'loading' }
  | { status: 'error'; message: string; signedOut: boolean }
  | { status: 'ready'; data: T }

/**
 * Loads data once, and again whenever `key` changes or `reload()` is called.
 * `load` receives an AbortSignal so a slow request is cancelled when the page closes.
 */
function useLoad<T>(load: (signal: AbortSignal) => Promise<T>, key: string) {
  const [state, setState] = useState<Loadable<T>>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const latestLoad = useRef(load)

  useEffect(() => {
    latestLoad.current = load
  })

  useEffect(() => {
    const controller = new AbortController()
    latestLoad
      .current(controller.signal)
      .then((data) => setState({ status: 'ready', data }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setState({
          status: 'error',
          message: errorMessage(error),
          signedOut: error instanceof ApiError && error.status === 401,
        })
      })
    return () => controller.abort()
  }, [key, attempt])

  function reload() {
    setState({ status: 'loading' })
    setAttempt((current) => current + 1)
  }

  return { state, reload }
}

export const useJobReviewState = (jobId: string) =>
  useLoad((signal) => getJobReviewState(jobId, signal), jobId)

/** `role` is the role of the person being reviewed. */
export const useReviewTags = (role: ReviewRole) =>
  useLoad((signal) => getReviewTags(role, signal), role)

export const usePendingReviews = () => useLoad((signal) => getPendingReviews(signal), 'pending')

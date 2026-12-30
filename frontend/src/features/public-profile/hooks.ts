import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'
import { getMoreReviews, getPublicProfile } from './api'
import type { ProfileRole, PublicProfile, PublicReview } from './types'

// Hooks: load the profile and the extra reviews, and hold loading/error state for the page.

type Result = { key: string; profile: PublicProfile | null; error: string }

/** Loads the profile. Runs again when the user id or the role in the URL changes. */
export function usePublicProfile(userId: string, role: ProfileRole | null) {
  const [result, setResult] = useState<Result | null>(null)
  // key identifies which profile the result belongs to, so an old result is never shown
  // for a new profile while it loads (e.g. after clicking "View as client").
  const key = `${userId}|${role ?? ''}`

  useEffect(() => {
    const request = new AbortController()
    getPublicProfile(userId, role, request.signal)
      .then((profile) => setResult({ key, profile, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult({ key, profile: null, error: errorMessage(cause) })
      })
    return () => request.abort() // leaving the page cancels the request
  }, [key, userId, role])

  const current = result?.key === key ? result : null
  return { profile: current?.profile ?? null, error: current?.error ?? '', loading: current === null }
}

/** The first reviews come with the profile; this loads the rest on request. */
export function useReviewList(profile: PublicProfile) {
  const [extra, setExtra] = useState<PublicReview[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  // The reviews shown = the first 5 from the profile + every page loaded since.
  const reviews = [...profile.reviews.items, ...extra]

  const loadMore = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const page = await getMoreReviews(profile.user_id, profile.role, profile.reviews.items.length + extra.length)
      setExtra((previous) => [...previous, ...page.items])
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [profile, extra.length])

  return { reviews, total: profile.reviews.total, loadMore, loading, error }
}

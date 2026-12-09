import { useEffect, useState } from 'react'
import { Link, Navigate, Outlet, useLocation } from 'react-router'
import { getCurrentAccount } from '../../auth'
import { getAccessToken } from '../../../shared/api/authToken'
import { getVerificationStatus } from '../api'
import { getVerificationDestination, verificationPaths } from '../progress'
import type { AnalyzedCard, NationalIdDraft, VerificationStatusResponse } from '../types'

type Progress = {
  email: string | null
  status: VerificationStatusResponse
}

type ProgressRequest =
  | { key: string; progress: Progress }
  | { key: string; error: string }

export function NationalIdRoutes() {
  const token = getAccessToken()
  return <VerificationFlow key={token} token={token} />
}

function VerificationFlow({ token }: { token: string | null }) {
  const { pathname, search, key } = useLocation()
  const [draft, setDraft] = useState<NationalIdDraft>({ front: null, back: null })
  const [card, setCard] = useState<AnalyzedCard | null>(null)
  const [request, setRequest] = useState<ProgressRequest | null>(null)
  const [attempt, setAttempt] = useState(0)
  const requestKey = `${key}:${attempt}`
  const currentRequest = request?.key === requestKey ? request : null

  useEffect(() => {
    if (!token) return

    const controller = new AbortController()
    const { signal } = controller

    void Promise.all([getCurrentAccount(token, signal), getVerificationStatus(signal)])
      .then(([account, status]) => {
        if (signal.aborted) return
        setRequest({
          key: requestKey,
          progress: { email: account.email, status },
        })
      })
      .catch((cause: unknown) => {
        if (signal.aborted) return
        setRequest({
          key: requestKey,
          error: cause instanceof Error ? cause.message : 'Could not check your verification progress.',
        })
      })

    return () => controller.abort()
  }, [token, requestKey])

  function updateDraft(change: Partial<NationalIdDraft>) {
    setCard(null)
    setDraft((current) => ({ ...current, ...change }))
  }

  if (!token && pathname !== verificationPaths.email) return <Navigate to="/auth" replace />
  if (!token) return <Outlet context={{ draft, updateDraft, card, setCard, progress: null }} />

  if (!currentRequest || 'error' in currentRequest) {
    return (
      <section className="mx-auto mt-8 max-w-[620px] rounded-2xl border border-[#d7e2de] bg-white p-8">
        <h1 className="text-3xl font-semibold">Verification</h1>
        {currentRequest && 'error' in currentRequest ? (
          <>
            <p role="alert" className="mt-4 text-sm text-red-700">{currentRequest.error}</p>
            <div className="mt-4 flex gap-4 text-sm font-semibold">
              <button type="button" className="underline" onClick={() => setAttempt((value) => value + 1)}>Retry</button>
              <Link to="/auth" className="underline">Sign in</Link>
            </div>
          </>
        ) : <p role="status" className="mt-4 text-sm">Checking verification progress…</p>}
      </section>
    )
  }

  const { progress } = currentRequest
  const currentCard = card?.submission_id === progress.status.submission_id ? card : null
  const path = pathname.replace(/\/$/, '')
  const replacingId = new URLSearchParams(search).has('replace')
  const destination = getVerificationDestination(path, progress.status, Boolean(currentCard), replacingId)

  if (destination !== path) return <Navigate to={destination} replace />

  return <Outlet context={{ draft, updateDraft, card: currentCard, setCard, progress }} />
}

import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { getVerificationStatus } from '../api'
import { verificationButton } from '../components/VerificationFrame'
import { VerificationStatusCard } from '../components/VerificationStatusCard'
import { VerificationStatusChecklist } from '../components/VerificationStatusChecklist'
import { useNationalIdDraft } from '../hooks'
import type { VerificationStatusResponse } from '../types'

const verifiedChecklist = [
  'Your verified badge is now on your profile',
  'Apply to jobs and send proposals',
  'Get paid securely with escrow protection',
]

export function VerificationStatusPage() {
  const { card } = useNationalIdDraft()
  const [result, setResult] = useState<VerificationStatusResponse | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const request = new AbortController()
    void getVerificationStatus(request.signal).then((status) => {
      if (!request.signal.aborted) setResult(status)
    }).catch((cause) => {
      if (!request.signal.aborted) setError(cause instanceof Error ? cause.message : 'Could not load verification status.')
    })
    return () => request.abort()
  }, [attempt])

  if (!result) {
    return (
      <section className="mx-auto mt-8 max-w-[620px] rounded-2xl border border-[#d7e2de] bg-white p-8">
        <h1 className="text-3xl font-semibold">Verification status</h1>
        {error ? (
          <>
            <p className="mt-4 text-sm text-red-700" role="alert">{error}</p>
            <div className="mt-4 flex gap-4 text-sm font-semibold">
              <button type="button" className="underline" onClick={() => {
                setError('')
                setAttempt((value) => value + 1)
              }}>Retry</button>
              <Link to="/auth" className="underline">Sign in</Link>
            </div>
          </>
        ) : <p className="mt-4 text-sm" role="status">Checking verification status…</p>}
      </section>
    )
  }

  const verified = result.account_verified || result.demo_verified
  const demoOnly = result.demo_verified && !result.account_verified
  const profileName = card?.submission_id === result.submission_id ? card?.full_name?.trim() : null
  const reviewChecklist = [
    result.phone_verified && 'Phone number confirmed',
    result.nid_status === 'ocr_only' && 'National ID analyzed',
    result.face_matched === true && 'Face matched with ID',
    result.liveliness_passed === true && 'Movement check complete',
  ].filter((item): item is string => Boolean(item))

  const initials = profileName?.split(/\s+/).slice(0, 2).map((word) => word[0]).join('').toUpperCase()

  return (
    <VerificationStatusCard
      status={verified ? 'verified' : 'pending'}
      badge={demoOnly ? 'Demo verified' : undefined}
      title={demoOnly ? 'Demo verification complete.' : verified ? 'It’s official. You’re verified.' : 'Verification pending'}
      description={verified
        ? demoOnly ? 'The demo checks passed. Your account verification status is unchanged.' : 'A little green badge. A big step toward your next great collaboration.'
        : 'Your identity verification is still pending.'}
    >
      {verified ? (
        <>
          {profileName && <div className="mb-5 flex items-center gap-3">
            <span aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-full bg-[#baf3e9] text-sm font-semibold">{initials}</span>
            <div className="min-w-0">
              <p className="text-sm font-semibold break-words">{profileName} <span aria-hidden="true">✓</span></p>
              <p className="mt-0.5 text-xs text-[#526d65]">{demoOnly ? 'Demo checks passed' : 'Identity verified · Ready to work'}</p>
            </div>
          </div>}
          <VerificationStatusChecklist items={demoOnly ? reviewChecklist : verifiedChecklist} />
        </>
      ) : (
        <>
          {reviewChecklist.length > 0 && <VerificationStatusChecklist items={reviewChecklist} outlined />}
          <div className="mt-5 flex items-start gap-3 rounded-xl bg-[#baf3e9] p-4">
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="size-5 shrink-0">
              <path d="M12 3 20 6v5c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-3Z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
            <div>
              <p className="text-sm font-semibold">What happens next?</p>
              <p className="mt-0.5 text-xs leading-5 text-[#435f57]">{result.face_matched === false
                ? 'The photo did not match your ID portrait. Try again with a clear, straight-on photo.'
                : result.nid_status === 'not_submitted'
                  ? 'Upload your national ID to start verification.'
                  : !result.phone_verified
                    ? 'The backend requires phone verification before it can mark the demo complete.'
                    : 'Check back here for the latest verification status.'}</p>
            </div>
          </div>
        </>
      )}

      {result.face_matched === false && (
        <Link to={card ? '/verification/face-check' : '/verification/national-id'} className="mt-5 inline-block text-sm font-semibold underline">Retry verification</Link>
      )}
      <div className="mt-5 grid gap-5 text-center">
        <Link to="/tasks" className={verificationButton}>
          {verified && <span aria-hidden="true">→</span>}
          {verified ? 'Find your first project' : 'Explore available jobs'}
        </Link>
        <Link to="/" className="inline-flex min-h-12 items-center justify-center rounded-xl border border-[#d7e2de] px-4 py-3 text-sm font-semibold hover:bg-[#f2f6f5]">
          Back to home
        </Link>
      </div>

    </VerificationStatusCard>
  )
}

import { Link } from 'react-router'
import { useAccountSession } from '../../auth'
import { verificationButton } from '../components/VerificationFrame'
import { VerificationStatusCard } from '../components/VerificationStatusCard'
import { VerificationStatusChecklist } from '../components/VerificationStatusChecklist'
import type { VerificationFailure } from '../types'
import { useNationalIdDraft } from '../hooks'

const verifiedChecklist = [
  'Your verified badge is now on your profile',
  'Apply to jobs and send proposals',
  'Get paid securely with escrow protection',
]

const failureMessages: Record<VerificationFailure, string> = {
  invalid_nid: 'The ID could not be read. Upload a clear photo of the front of your national ID.',
  face_mismatch: 'The photo did not match the portrait on your ID.',
  liveliness_failed: 'The movement check did not pass.',
}

export function VerificationStatusPage() {
  const { session } = useAccountSession()
  const { card, progress } = useNationalIdDraft()
  if (!progress) return null
  const { status: result } = progress

  const verified = result.status === 'succeeded'
  const failed = result.status === 'failed'
  const invalidId = result.fail_reasons.includes('invalid_nid')
  const demoOnly = result.demo_verified && !result.account_verified
  const profileName = card?.submission_id === result.submission_id ? card?.full_name?.trim() : null
  const reviewChecklist = [
    result.email_verified && 'Email address confirmed',
    result.nid_status === 'ocr_only' && 'National ID analyzed',
    result.nid_confirmed && 'National ID details confirmed',
    result.face_matched === true && 'Face matched with ID',
    result.liveliness_passed === true && 'Movement check complete',
  ].filter((item): item is string => Boolean(item))

  const initials = profileName?.split(/\s+/).slice(0, 2).map((word) => word[0]).join('').toUpperCase()

  return (
    <VerificationStatusCard
      status={result.status}
      badge={demoOnly ? 'Demo verified' : undefined}
      title={demoOnly ? 'Demo verification complete.' : verified ? 'It’s official. You’re verified.' : failed ? 'Verification failed' : 'Verification pending'}
      description={verified
        ? demoOnly ? 'The demo checks passed. Your account verification status is unchanged. Since NID validity check is not active now, we are using demo verifcaiton.' : 'A little green badge. A big step toward your next great collaboration.'
        : failed ? 'Review the issues below and retry the affected step.' : 'Your identity verification is still pending.'}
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
          {failed ? (
            <div className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">
              <p className="font-semibold">Why verification failed</p>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {result.fail_reasons.map((reason) => <li key={reason}>{failureMessages[reason]}</li>)}
              </ul>
            </div>
          ) : (
            <div className="mt-5 rounded-xl bg-[#baf3e9] p-4">
              <p className="text-sm font-semibold">What happens next?</p>
              <p className="mt-0.5 text-xs leading-5 text-[#435f57]">
                {!result.email_verified
                  ? 'Verify your email address to continue.'
                  : result.nid_status === 'not_submitted'
                    ? 'Upload your national ID to start verification.'
                    : 'Check back here for the latest verification status.'}
              </p>
            </div>
          )}
        </>
      )}

      {failed && (
        <Link to={invalidId ? '/verification/national-id?replace=1' : '/verification/face-check'} className="mt-5 inline-block text-sm font-semibold underline">
          {invalidId ? 'Upload a new ID' : 'Retake face check'}
        </Link>
      )}
      <div className="mt-5 grid gap-5 text-center">
        {verified && session.status === 'authenticated' && (
          <>
            {session.account.roles.includes('worker') && <Link to="/tasks" className={verificationButton}>Find work</Link>}
            {session.account.roles.includes('client') && <Link to="/tasks/new" className={verificationButton}>Post a job</Link>}
          </>
        )}
        <Link to="/" className="inline-flex min-h-12 items-center justify-center rounded-xl border border-[#d7e2de] px-4 py-3 text-sm font-semibold hover:bg-[#f2f6f5]">
          Back to home
        </Link>
      </div>

    </VerificationStatusCard>
  )
}

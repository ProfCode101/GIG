import { Link } from 'react-router'
import { verificationButton } from '../components/VerificationFrame'
import { VerificationStatusCard } from '../components/VerificationStatusCard'
import { VerificationStatusChecklist } from '../components/VerificationStatusChecklist'
import { useNationalIdDraft } from '../hooks'
import type { VerificationStatus } from '../types'

const reviewChecklist = ['Email address confirmed', 'National ID received', 'Liveness check complete']

const verifiedChecklist = [
  'Your verified badge is now on your profile',
  'Apply to jobs and send proposals',
  'Get paid securely with escrow protection',
]

export function VerificationStatusPage({ status }: { status: VerificationStatus }) {
  const verified = status === 'verified'
  const { draft } = useNationalIdDraft()
  const profileName = draft.name.trim() || 'Alex Morgan'
  const initials = profileName.split(/\s+/).slice(0, 2).map((word) => word[0]).join('').toUpperCase()

  return (
    <VerificationStatusCard
      status={status}
      title={verified ? 'It’s official. You’re verified.' : 'You’re all set. We’re on it.'}
      description={verified
        ? 'A little green badge. A big step toward your next great collaboration.'
        : 'This is what you’ll see while your identity verification is under review.'}
    >
      {verified ? (
        <>
          <div className="mb-5 flex items-center gap-3">
            <span aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-full bg-[#baf3e9] text-sm font-semibold">{initials}</span>
            <div className="min-w-0">
              <p className="text-sm font-semibold break-words">{profileName} <span aria-hidden="true">✓</span></p>
              <p className="mt-0.5 text-xs text-[#526d65]">Identity verified · Ready to work</p>
            </div>
          </div>
          <VerificationStatusChecklist items={verifiedChecklist} />
        </>
      ) : (
        <>
          <VerificationStatusChecklist items={reviewChecklist} outlined />
          <div className="mt-5 flex items-start gap-3 rounded-xl bg-[#baf3e9] p-4">
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="size-5 shrink-0">
              <path d="M12 3 20 6v5c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-3Z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
            <div>
              <p className="text-sm font-semibold">What happens next?</p>
              <p className="mt-0.5 text-xs leading-5 text-[#435f57]">Once review is complete, this page shows your verification result.</p>
            </div>
          </div>
        </>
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

      <p className="mt-5 text-center text-[11px] text-[#526d65]">
        Demo status · {verified ? 'Sample verification result' : 'Reference DEMO-0842'}
      </p>
      <div className="mt-2 text-center">
        <Link to={verified ? '/verification/status' : '/verification/status/verified'} className="text-xs font-medium text-[#12684f] underline underline-offset-2">
          {verified ? 'Preview pending status' : 'Preview verified status'}
        </Link>
      </div>
    </VerificationStatusCard>
  )
}

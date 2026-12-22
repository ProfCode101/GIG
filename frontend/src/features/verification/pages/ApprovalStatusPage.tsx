import { useEffect } from 'react'
import { Link, Navigate } from 'react-router'
import { useAccountSession } from '../../auth'
import { rejectionLabel, refreshMyAccess, useMyAccess } from '../../admin'
import { VerificationStatusCard } from '../components/VerificationStatusCard'
import { verificationButton } from '../components/VerificationFrame'

const secondaryButton =
  'inline-flex min-h-12 items-center justify-center rounded-xl border border-[#d7e2de] px-4 py-3 text-sm font-semibold hover:bg-[#f2f6f5]'

/** Where an unverified member waits for an admin's decision, and sees the reason if rejected. */
export function ApprovalStatusPage() {
  const { session } = useAccountSession()
  const access = useMyAccess()

  // Always show the latest decision when this page opens.
  useEffect(() => refreshMyAccess(), [])

  if (session.status === 'signed_out') return <Navigate to="/auth" replace state={{ returnTo: '/verification/approval' }} />
  if (access.status !== 'ready') {
    return (
      <div role="status" className="mx-auto mt-8 max-w-[620px] rounded-2xl border border-[#d7e2de] bg-white p-8 text-sm text-[#526d65]">
        {access.status === 'error' ? 'Could not load your verification status. Refresh the page to try again.' : 'Checking your verification status…'}
      </div>
    )
  }

  const { verification_status: status, latest_request: latest } = access.access
  const roles = session.status === 'authenticated' ? session.account.roles : []

  if (status === 'not_submitted') return <Navigate to="/verification" replace />

  if (status === 'verified') {
    return (
      <VerificationStatusCard status="succeeded" title="It’s official. You’re verified." description="An admin approved your identity. You can now post and apply for tasks.">
        <div className="mt-5 grid gap-5 text-center">
          {roles.includes('worker') && <Link to="/tasks" className={verificationButton}>Find work</Link>}
          {roles.includes('client') && <Link to="/tasks/new" className={verificationButton}>Post a job</Link>}
          <Link to="/dashboard" className={secondaryButton}>Go to dashboard</Link>
        </div>
      </VerificationStatusCard>
    )
  }

  if (status === 'rejected') {
    return (
      <VerificationStatusCard status="failed" title="Verification not approved" description="An admin reviewed your documents and couldn’t approve them. Your account is locked until new documents are approved. Fix the issue below and submit again.">
        <div className="rounded-xl bg-red-50 p-4 text-sm text-red-800">
          <p className="font-semibold">Reason: {rejectionLabel(latest?.rejection_reason_code ?? null)}</p>
          {latest?.rejection_note && <p className="mt-1">“{latest.rejection_note}”</p>}
        </div>
        <div className="mt-5 grid gap-5 text-center">
          <Link to="/verification/national-id?replace=1" className={verificationButton}>Submit documents again</Link>
          <Link to="/" className={secondaryButton}>Back to home</Link>
        </div>
      </VerificationStatusCard>
    )
  }

  return (
    <VerificationStatusCard status="pending" title="Waiting for admin approval" description="Thanks! Your national ID and selfie were sent to our team.">
      <div className="rounded-xl bg-[#baf3e9] p-4">
        <p className="text-sm font-semibold">What happens next?</p>
        <p className="mt-0.5 text-xs leading-5 text-[#435f57]">
          An admin will compare your ID with your selfie. Until then, the rest of the site stays locked. Once approved, you’ll get the Verified badge and can post and apply for tasks.
          {latest && ` Submitted ${new Date(latest.submitted_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}.`}
        </p>
      </div>
      <div className="mt-5 grid gap-5 text-center">
        <button type="button" onClick={refreshMyAccess} className={verificationButton}>Check again</button>
        <Link to="/" className={secondaryButton}>Back to home</Link>
      </div>
    </VerificationStatusCard>
  )
}

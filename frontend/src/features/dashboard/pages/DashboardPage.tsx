import { FundingJobs } from '../../payments/components/FundingJobs'
import { Link } from 'react-router'
import { useAccountSession } from '../../auth'
import { Button } from '../../../shared/components/Button'

export function DashboardPage() {
  const { session, refreshAccount } = useAccountSession()

  return (
    <section className="mx-auto max-w-3xl rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-8">
      <h1 className="text-3xl font-semibold tracking-tight">Dashboard</h1>
      {session.status === 'loading' && <p role="status" className="mt-3 text-sm text-[#526d65]">Loading your account…</p>}
      {session.status === 'signed_out' && (
        <Link to="/auth" state={{ returnTo: '/dashboard' }} className="mt-4 inline-block font-semibold text-[#12684f] underline">
          Log in to open your dashboard
        </Link>
      )}
      {session.status === 'error' && (
        <>
          <p role="alert" className="mt-3 text-sm text-red-700">Your account could not be loaded.</p>
          <Button className="mt-4" onClick={refreshAccount}>Try again</Button>
        </>
      )}
      {session.status === 'authenticated' && (
        <>
          <p className="mt-3 text-[#526d65]">Welcome, {session.account.full_name}.</p>
          <div className="mt-5 flex flex-wrap gap-4 text-sm font-semibold text-[#12684f]">
            <Link to="/profile" className="underline">View your profile</Link>
            {session.account.roles.includes('client') && <Link to="/tasks/new" className="underline">Post a gig</Link>}
            {session.account.roles.includes('worker') && <Link to="/tasks" className="underline">Find work</Link>}
          </div>
          {session.account.roles.includes('client') && <FundingJobs />}
          {session.account.roles.includes('worker') && <FundingJobs worker />}
        </>
      )}
    </section>
  )
}

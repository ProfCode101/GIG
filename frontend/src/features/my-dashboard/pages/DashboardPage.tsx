import { Link } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { useAccountSession } from '../../auth'
import { FundingJobs } from '../../payments/components/FundingJobs'
import { PendingReviews } from '../../reviews'
import { ActiveWorkCard } from '../components/ActiveWorkCard'
import { ApplicationsList } from '../components/ApplicationsList'
import { EarningsChart } from '../components/EarningsChart'
import { StatCards } from '../components/StatCards'
import { ProfileCard, ReputationCard, WorkspaceTip } from '../components/SideCards'
import { useWorkerDashboard } from '../hooks'
import { longDay } from '../service'

const greenButton = 'inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094]'
// Nahian's FundingJobs brings its own top border and spacing; inside a card we don't need them
const fundingCard = 'rounded-2xl border border-[#d7e2de] bg-white p-6 [&>div]:mt-0 [&>div]:border-t-0 [&>div]:pt-0'

/** Payments and escrow, from the payments module (Nahian's FundingJobs, used as it is). */
function PaymentsSection({ client, worker }: { client: boolean; worker: boolean }) {
  if (!client && !worker) return null
  return (
    <section aria-labelledby="payments-title" className="mt-10">
      <h2 id="payments-title" className="text-lg font-semibold">Payments and escrow</h2>
      <p className="mt-1 text-sm text-[#526d65]">Fund your jobs, open a workspace, and follow every payment.</p>
      <div className={`mt-4 grid gap-4 ${client && worker ? 'lg:grid-cols-2' : ''}`}>
        {client && (
          <div className={fundingCard}>
            <p className="mb-2 text-xs font-semibold tracking-wide text-[#526d65] uppercase">As a client</p>
            <FundingJobs />
          </div>
        )}
        {worker && (
          <div className={fundingCard}>
            <p className="mb-2 text-xs font-semibold tracking-wide text-[#526d65] uppercase">As a worker</p>
            <FundingJobs worker />
          </div>
        )}
      </div>
    </section>
  )
}

function WorkerView({ firstName }: { firstName: string }) {
  const { data, error, loading, reload } = useWorkerDashboard(true)
  return (
    <>
      {error && (
        <div role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-sm text-red-800">
          {error} <Button variant="secondary" className="ml-2 min-h-9 py-1" onClick={reload}>Try again</Button>
        </div>
      )}
      {loading && !data && <p role="status" className="mt-6 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading your dashboard…</p>}
      {data && (
        <>
          <StatCards data={data} />
          <div className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="min-w-0 space-y-6">
              {data.active_work.length > 0 ? (
                data.active_work.map((work) => <ActiveWorkCard key={work.job_id} work={work} />)
              ) : (
                <div className="rounded-2xl border border-[#d7e2de] bg-white p-6">
                  <h2 className="text-lg font-semibold">Your active work</h2>
                  <p className="mt-2 text-sm text-[#526d65]">
                    No active projects right now{firstName ? `, ${firstName}` : ''}. When a client hires you, the job shows up here.
                  </p>
                </div>
              )}
              <ApplicationsList applications={data.applications} pending={data.pending_applications} onChanged={reload} />
              <EarningsChart months={data.earnings_by_month} />
            </div>
            <aside className="space-y-4" aria-label="Your profile and reputation">
              <ProfileCard profile={data.profile} />
              <ReputationCard reputation={data.reputation} />
              <WorkspaceTip />
            </aside>
          </div>
        </>
      )}
    </>
  )
}

export function DashboardPage() {
  const { session, refreshAccount } = useAccountSession()

  if (session.status === 'loading') {
    return <p role="status" className="mx-auto max-w-6xl text-sm text-[#526d65]">Loading your account…</p>
  }
  if (session.status === 'signed_out') {
    return (
      <section className="mx-auto max-w-3xl rounded-2xl border border-[#d7e2de] bg-white p-8">
        <h1 className="text-3xl font-semibold tracking-tight">Dashboard</h1>
        <Link to="/auth" state={{ returnTo: '/dashboard' }} className="mt-4 inline-block font-semibold text-[#12684f] underline">
          Log in to open your dashboard
        </Link>
      </section>
    )
  }
  if (session.status !== 'authenticated') {
    return (
      <section className="mx-auto max-w-3xl rounded-2xl border border-[#d7e2de] bg-white p-8">
        <p role="alert" className="text-sm text-red-700">Your account could not be loaded.</p>
        <Button className="mt-4" onClick={refreshAccount}>Try again</Button>
      </section>
    )
  }

  const { account } = session
  const firstName = account.full_name.split(' ')[0]
  const worker = account.roles.includes('worker')
  const client = account.roles.includes('client')

  return (
    <div className="mx-auto max-w-6xl">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-wide text-[#526d65] uppercase">
            {worker ? 'GIG worker dashboard' : 'Dashboard'} · {longDay()}
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">Make good things, {firstName}.</h1>
          <p className="mt-2 text-sm text-[#526d65]">Your work, your momentum, and a clear view of what’s next.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          {client && (
            <Link to="/client/jobs" className="inline-flex min-h-11 items-center rounded-xl border border-[#d7e2de] bg-white px-5 text-sm font-semibold hover:bg-[#e6f6f1]">
              Client view: My jobs →
            </Link>
          )}
          {worker && <Link to="/tasks" className={greenButton}>⌕ Find GIG</Link>}
        </div>
      </div>

      <PendingReviews />

      {worker ? (
        <WorkerView firstName={firstName} />
      ) : (
        <div className="mt-8 rounded-2xl border border-[#d7e2de] bg-white p-6">
          <h2 className="text-lg font-semibold">{client ? 'Your jobs live on My jobs' : 'Choose how you use GIG'}</h2>
          <p className="mt-2 text-sm text-[#526d65]">
            {client
              ? 'Your posted jobs, proposals, escrow and spending are all on the My jobs page.'
              : 'Set up a client or worker profile to start posting or finding work.'}
          </p>
          <Link to={client ? '/client/jobs' : '/profile'} className={`mt-4 ${greenButton}`}>{client ? 'Open My jobs' : 'Open your profile'}</Link>
        </div>
      )}

      <PaymentsSection client={client} worker={worker} />
    </div>
  )
}

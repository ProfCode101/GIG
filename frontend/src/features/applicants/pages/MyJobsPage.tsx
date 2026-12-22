import { Link } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { useAccountSession } from '../../auth'
import { BriefTip, EscrowOverview, RecentActivity, StatCards } from '../components/ClientOverview'
import { JobCard } from '../components/JobCard'
import { useClientSummary, useMyJobs } from '../hooks'
import { greeting, longDay } from '../service'

export function MyJobsPage() {
  const { data, error, loading, reload } = useMyJobs()
  const summary = useClientSummary()
  const { session } = useAccountSession()
  const firstName = session.status === 'authenticated' ? session.account.full_name.split(' ')[0] : ''
  const jobs = data?.items ?? []
  const open = jobs.filter((job) => !['payment_released', 'cancelled'].includes(job.status))
  const done = jobs.filter((job) => ['payment_released', 'cancelled'].includes(job.status))

  return (
    <div className="mx-auto max-w-6xl">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-wide text-[#526d65] uppercase">Client dashboard · {longDay()}</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">
            {greeting()}{firstName ? `, ${firstName}` : ''}.
          </h1>
          <p className="mt-2 text-sm text-[#526d65]">A little overview of the good things you’re building.</p>
        </div>
        <Link to="/tasks/new" className="inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094]">
          + Post a job
        </Link>
      </div>

      {error && (
        <div role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-sm text-red-800">
          {error} <Button variant="secondary" className="ml-2 min-h-9 py-1" onClick={reload}>Try again</Button>
        </div>
      )}
      {loading && !data && <p role="status" className="mt-6 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading your jobs…</p>}

      {summary.data && <StatCards summary={summary.data} />}
      {summary.error && <p role="alert" className="mt-6 text-sm text-red-700">Your overview could not be loaded: {summary.error}</p>}

      <div className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0">
          {data && jobs.length === 0 && (
            <div className="rounded-2xl border border-[#d7e2de] bg-white p-8 text-center">
              <p className="font-semibold">You haven’t posted a job yet.</p>
              <p className="mt-1 text-sm text-[#526d65]">Post one, fund it, and verified workers can start applying.</p>
            </div>
          )}

          {open.length > 0 && (
            <section aria-labelledby="active-title">
              <h2 id="active-title" className="text-lg font-semibold">Your active jobs</h2>
              <div className="mt-4 space-y-4">{open.map((job) => <JobCard key={job.id} job={job} />)}</div>
            </section>
          )}
          {done.length > 0 && (
            <section aria-labelledby="done-title" className="mt-10">
              <h2 id="done-title" className="text-lg font-semibold">Finished and cancelled</h2>
              <div className="mt-4 space-y-4">{done.map((job) => <JobCard key={job.id} job={job} />)}</div>
            </section>
          )}
        </div>

        <aside className="space-y-4" aria-label="Overview">
          {summary.data && <EscrowOverview summary={summary.data} />}
          {summary.data && <RecentActivity summary={summary.data} />}
          <BriefTip />
        </aside>
      </div>
    </div>
  )
}

import { useState } from 'react'
import { Link } from 'react-router'
import { JobDetailModal } from '../components/JobDetailModal'
import { JobFilters } from '../components/JobFilters'
import { useJobBrowser } from '../hooks'
import { JobCard } from '../components/JobCard'

const buttonClass =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

function AccessMessage({ error }: { error: string }) {
  const isSignIn = error.includes('Please sign in')
  const needsWorkerAccount = error.includes('Only workers')
  return (
    <div role="alert" className="rounded-2xl border border-[#d7e2de] bg-white p-6 sm:p-8">
      <h2 className="text-xl font-semibold">{isSignIn ? 'Sign in to find work' : needsWorkerAccount ? 'Worker account required' : 'Worker verification required'}</h2>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#526d65]">{error}</p>
      <div className="mt-5 flex flex-wrap gap-3">
        <Link to={isSignIn || needsWorkerAccount ? '/auth' : '/verification'} className="inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#239f76]">
          {isSignIn ? 'Sign in' : needsWorkerAccount ? 'Switch accounts' : 'Continue verification'}
        </Link>
        {isSignIn && <Link to="/auth/register" className={buttonClass}>Create an account</Link>}
      </div>
    </div>
  )
}

export function BrowseJobsPage() {
  const jobBrowser = useJobBrowser()
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null)
  const accessBlocked = /Please sign in|identity must be verified/i.test(jobBrowser.error)
  const currentPage = Math.floor(jobBrowser.offset / jobBrowser.pageSize) + 1

  return (
    <section aria-labelledby="jobs-title">
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#baf3e9] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-[#063830]">Worker workspace</span>
          <h1 id="jobs-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Find your next job</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">Explore open jobs and send clients an offer that fits the work.</p>
        </div>
        <Link to="/offers" className={buttonClass}>My offers</Link>
      </div>

      <div className="mt-6">
        {accessBlocked ? (
          <AccessMessage error={jobBrowser.error} />
        ) : (
          <>
            <JobFilters
              filters={jobBrowser.filters}
              onChange={jobBrowser.setFilters}
              onSubmit={(event) => {
                event.preventDefault()
                jobBrowser.applyFilters()
              }}
              disabled={jobBrowser.loading}
            />
            {jobBrowser.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{jobBrowser.error}</p>}
            <div className="mt-7 flex items-center justify-between gap-4">
              <p className="text-sm text-[#526d65]">
                {jobBrowser.loading ? 'Searching open jobs…' : `${jobBrowser.total} open ${jobBrowser.total === 1 ? 'job' : 'jobs'}`}
              </p>
              <button type="button" onClick={jobBrowser.refresh} disabled={jobBrowser.loading} className="text-sm font-semibold text-[#12684f] hover:underline disabled:opacity-50">Refresh results</button>
            </div>
            {jobBrowser.loading ? (
              <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading available jobs…</div>
            ) : jobBrowser.jobs.length ? (
              <>
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  {jobBrowser.jobs.map((job) => (
                    <JobCard key={job.id} job={job} onOpen={setSelectedJobId} />
                  ))}
                </div>
                <div className="mt-6 flex items-center justify-between gap-4">
                  <button type="button" className={buttonClass} disabled={jobBrowser.offset === 0 || jobBrowser.loading} onClick={() => jobBrowser.setOffset(Math.max(0, jobBrowser.offset - jobBrowser.pageSize))}>Previous</button>
                  <span className="text-sm text-[#526d65]">Page {currentPage}</span>
                  <button type="button" className={buttonClass} disabled={!jobBrowser.hasNextPage || jobBrowser.loading} onClick={() => jobBrowser.setOffset(jobBrowser.offset + jobBrowser.pageSize)}>Next</button>
                </div>
              </>
            ) : (
              <div className="mt-5 rounded-2xl border border-dashed border-[#b8d5ca] bg-white p-10 text-center">
                <h2 className="text-lg font-semibold">No jobs match those filters</h2>
                <p className="mt-2 text-sm text-[#526d65]">Try widening your budget or location filters, or clear them to see all open jobs.</p>
              </div>
            )}
          </>
        )}
      </div>

      {selectedJobId && (
        <JobDetailModal
          jobId={selectedJobId}
          onClose={() => setSelectedJobId(null)}
          onApplied={jobBrowser.refresh}
        />
      )}
    </section>
  )
}

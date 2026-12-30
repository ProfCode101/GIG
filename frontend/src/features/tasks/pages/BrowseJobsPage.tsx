// The Find Work screen. It only displays; the data and actions come from useTaskBrowser (hooks.ts).

import { Link, useLocation } from 'react-router'
import { JobFilters } from '../components/JobFilters'
import { JobCard } from '../components/JobCard'
import { useTaskBrowser, useTaskFilterOptions } from '../hooks'

// Styling for the secondary buttons.
const buttonClass =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

// Shown instead of the list when the user is not signed in, not a worker, or not verified.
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

// The page itself.
export function BrowseJobsPage() {
  const taskBrowser = useTaskBrowser()
  const filterOptions = useTaskFilterOptions()
  const location = useLocation()
  // Keep the same URL style (/jobs or /tasks) when opening a job.
  const detailBasePath = location.pathname.startsWith('/jobs') ? '/jobs' : '/tasks'
  // Decides from the error message text whether access was refused.
  const accessBlocked = /Please sign in|Please log in|identity must be verified|Only workers/i.test(taskBrowser.error)
  // offset 0 -> page 1, offset 20 -> page 2, ...
  const currentPage = Math.floor(taskBrowser.tasks.offset / taskBrowser.tasks.limit) + 1

  return (
    <section aria-labelledby="jobs-title">
      {/* Header: title and "My applications" link */}
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#baf3e9] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-[#063830]">Worker workspace</span>
          <h1 id="jobs-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Find your next job</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">Explore open jobs and send clients an offer that fits the work.</p>
        </div>
        <Link to="/offers" className={buttonClass}>My applications</Link>
      </div>

      <div className="mt-6">
        {accessBlocked ? (
          <AccessMessage error={taskBrowser.error} />
        ) : (
          <>
            {filterOptions.error && (
              <div role="alert" className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-red-50 p-4 text-sm text-red-800">
                <span>{filterOptions.error}</span>
                <button type="button" onClick={filterOptions.retry} className="font-semibold underline">Retry loading filters</button>
              </div>
            )}
            {/* Filter form (components/JobFilters.tsx) */}
            <JobFilters
              filters={taskBrowser.filters}
              categories={filterOptions.categories}
              divisions={filterOptions.divisions}
              optionsLoading={filterOptions.loading}
              onChange={taskBrowser.setFilters}
              onSubmit={(event) => {
                event.preventDefault()
                taskBrowser.applyFilters()
              }}
              disabled={taskBrowser.loading}
            />
            {taskBrowser.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{taskBrowser.error}</p>}
            {/* Result count and refresh button */}
            <div className="mt-7 flex items-center justify-between gap-4">
              <p className="text-sm text-[#526d65]">
                {taskBrowser.loading ? 'Searching open jobs…' : `${taskBrowser.tasks.total} open ${taskBrowser.tasks.total === 1 ? 'job' : 'jobs'}`}
              </p>
              <button type="button" onClick={taskBrowser.refresh} disabled={taskBrowser.loading} className="text-sm font-semibold text-[#12684f] hover:underline disabled:opacity-50">Refresh results</button>
            </div>
            {taskBrowser.loading ? (
              <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading available jobs…</div>
            ) : taskBrowser.tasks.items.length ? (
              <>
                {/* One JobCard per job, 2 columns on large screens */}
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  {taskBrowser.tasks.items.map((task) => (
                    <JobCard key={task.id} task={task} detailPath={`${detailBasePath}/${task.id}`} />
                  ))}
                </div>
                {/* Pagination */}
                <div className="mt-6 flex items-center justify-between gap-4">
                  <button type="button" className={buttonClass} disabled={taskBrowser.tasks.offset === 0 || taskBrowser.loading} onClick={() => taskBrowser.setOffset(Math.max(0, taskBrowser.tasks.offset - taskBrowser.tasks.limit))}>Previous</button>
                  <span className="text-sm text-[#526d65]">Page {currentPage}</span>
                  <button type="button" className={buttonClass} disabled={taskBrowser.tasks.offset + taskBrowser.tasks.limit >= taskBrowser.tasks.total || taskBrowser.loading} onClick={() => taskBrowser.setOffset(taskBrowser.tasks.offset + taskBrowser.tasks.limit)}>Next</button>
                </div>
              </>
            ) : (
              <div className="mt-5 rounded-2xl border border-dashed border-[#b8d5ca] bg-white p-10 text-center">
                {/* Shown when nothing matches */}
                <h2 className="text-lg font-semibold">No jobs match those filters</h2>
                <p className="mt-2 text-sm text-[#526d65]">Try widening your budget or location filters, or clear them to see all open jobs.</p>
              </div>
            )}
          </>
        )}
      </div>

    </section>
  )
}

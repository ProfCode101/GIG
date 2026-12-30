// One job's details and the apply form.
// JobDetailPage (bottom) reads jobId from the URL; JobDetailContent loads and displays it.

import { Link, useParams } from 'react-router'
import { OfferForm } from '../../offers'
import { useTaskDetail } from '../hooks'

const buttonClass =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1]'

// Shows, in order of priority: loading, error, the job, or "Job unavailable".
function JobDetailContent({ jobId }: { jobId: string }) {
  const { task, loading, error } = useTaskDetail(jobId)
  // Choose the error heading and button from the error message text.
  const isSignIn = error.includes('Please sign in') || error.includes('Please log in')
  const needsWorkerAccount = error.includes('Only workers')
  const needsVerification = error.includes('identity must be verified')
  // Date -> readable text.
  const submittedDate = (value: string) => {
    const date = new Date(value)
    return Number.isNaN(date.valueOf())
      ? 'Date unavailable'
      : date.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
  }

  return (
    <section aria-labelledby="job-detail-title" className="mx-auto max-w-6xl">
      <Link to="/tasks" className="text-sm font-semibold text-[#12684f] hover:underline">
        ← Back to available jobs
      </Link>

      {loading ? (
        <div role="status" className="mt-6 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">
          Loading job details…
        </div>
      ) : error ? (
        <div role="alert" className="mt-6 rounded-2xl border border-[#d7e2de] bg-white p-6 sm:p-8">
          <h1 id="job-detail-title" className="text-xl font-semibold">
            {isSignIn ? 'Sign in to view this job' : needsWorkerAccount ? 'Worker account required' : needsVerification ? 'Worker verification required' : 'Unable to load this job'}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[#526d65]">{error}</p>
          {(isSignIn || needsWorkerAccount || needsVerification) && (
            <Link to={isSignIn || needsWorkerAccount ? '/auth' : '/verification'} className={`${buttonClass} mt-5`}>
              {isSignIn ? 'Sign in' : needsWorkerAccount ? 'Switch accounts' : 'Continue verification'}
            </Link>
          )}
        </div>
      ) : task ? (
        <div className="mt-5 grid items-start gap-6 lg:grid-cols-[minmax(0,1.65fr)_minmax(19rem,0.85fr)]">
          {/* Left side: the job itself */}
          <article className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wide text-[#526d65]">
              Job details &amp; apply <span className="px-1 text-[#a1b4ad]">/</span> {task.category_name}
            </p>
            <h1 id="job-detail-title" className="mt-3 text-3xl font-semibold tracking-tight text-[#063830] sm:text-4xl">
              {task.title}
            </h1>
            <p className="mt-2 text-sm text-[#526d65]">
              Posted {submittedDate(task.posted_at)} <span className="px-1">·</span>{task.is_remote ? 'Remote' : 'On-site'}
            </p>

            {/* Budget and deadline box */}
            <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#d7e2de] bg-white p-5">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-[#526d65]">Fixed job budget</p>
                <p className="mt-1 text-2xl font-bold text-[#063830]">৳{task.budget_taka.toLocaleString('en-BD')}</p>
                <p className="mt-1 text-xs text-[#526d65]">The task price is set by the client.</p>
              </div>
              <span className="rounded-full bg-[#e6f6f1] px-3 py-1.5 text-xs font-semibold text-[#12684f]">
                Apply by {submittedDate(task.deadline_at)}
              </span>
            </div>

            {/* Description, duration, location and skills */}
            <section className="mt-6 rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6">
              <h2 className="text-lg font-semibold text-[#063830]">About this job</h2>
              <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-[#435f57]">{task.description}</p>

              <dl className="mt-6 grid gap-4 border-t border-[#e5ece9] pt-5 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-xs text-[#526d65]">Duration</dt>
                  <dd className="mt-1 font-semibold">{task.duration_value} {task.duration_unit}</dd>
                </div>
                <div>
                  <dt className="text-xs text-[#526d65]">Location</dt>
                  <dd className="mt-1 font-semibold">
                    {task.is_remote ? 'Remote' : [task.area_name, task.district_name].filter(Boolean).join(', ') || 'Location unavailable'}
                  </dd>
                </div>
              </dl>

              {task.skills.length > 0 && (
                <div className="mt-6 border-t border-[#e5ece9] pt-5">
                  <h3 className="text-sm font-semibold text-[#063830]">Skills required</h3>
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {task.skills.map((skill) => (
                      <li key={skill.id} className="rounded-full border border-[#d7e2de] bg-[#f7faf9] px-3 py-1.5 text-xs text-[#435f57]">
                        {skill.name}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          </article>

          {/* Right side: already applied -> show status, otherwise the apply form (features/offers) */}
          <aside className="lg:sticky lg:top-6">
            {task.my_application ? (
              <div role="status" className="rounded-2xl border border-[#d7e2de] bg-white p-5 shadow-sm sm:p-6">
                <h2 className="text-xl font-semibold text-[#063830]">You have already applied</h2>
                <p className="mt-2 text-sm text-[#526d65]">
                  Application status: {task.my_application.status.replaceAll('_', ' ')}.
                </p>
                <Link to="/offers" className="mt-4 inline-flex text-sm font-semibold text-[#12684f] underline underline-offset-2">
                  View my applications
                </Link>
              </div>
            ) : (
              <OfferForm jobId={task.id} budgetTaka={task.budget_taka} />
            )}
          </aside>
        </div>
      ) : (
        <div role="alert" className="mt-6 rounded-2xl border border-[#d7e2de] bg-white p-6">
          <h1 id="job-detail-title" className="text-xl font-semibold">Job unavailable</h1>
          <p className="mt-2 text-sm text-[#526d65]">This job may have closed or been removed.</p>
        </div>
      )}
    </section>
  )
}

// useParams reads :jobId from the route /tasks/:jobId.
export function JobDetailPage() {
  const { jobId } = useParams()
  if (!jobId) {
    return (
      <section role="alert" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
        <h1 className="text-xl font-semibold">Job not found</h1>
        <Link to="/tasks" className="mt-4 inline-block text-sm font-semibold text-[#12684f] hover:underline">
          Back to available jobs
        </Link>
      </section>
    )
  }

  return <JobDetailContent jobId={jobId} />
}

import type { JobRead } from '../types'

type JobCardProps = {
  job: JobRead
  onOpen: (jobId: string) => void
}

function formatBudget(amount: number) {
  return new Intl.NumberFormat('en-BD').format(amount)
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf())
    ? 'Deadline not available'
    : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function JobCard({ job, onOpen }: JobCardProps) {
  return (
    <article className="flex h-full flex-col rounded-2xl border border-[#d7e2de] bg-white p-5 transition-shadow hover:shadow-lg hover:shadow-[#063830]/5 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full bg-[#e6f6f1] px-3 py-1 text-xs font-semibold text-[#12684f]">Category {job.category_id}</span>
        <span className="rounded-full bg-[#f2f6f5] px-3 py-1 text-xs font-medium text-[#526d65]">
          {job.is_remote ? 'Remote' : 'On-site'}
        </span>
      </div>
      <h2 className="mt-4 text-xl font-semibold tracking-tight">{job.title}</h2>

      <dl className="mt-4 grid flex-1 grid-cols-2 gap-3 border-t border-[#e5ece9] pt-4 text-sm">
        <div>
          <dt className="text-xs text-[#526d65]">Budget</dt>
          <dd className="mt-1 font-semibold">৳{formatBudget(job.budget_tk)}</dd>
        </div>
        <div>
          <dt className="text-xs text-[#526d65]">Duration</dt>
          <dd className="mt-1 font-semibold">{job.duration_value} {job.duration_unit}</dd>
        </div>
        <div>
          <dt className="text-xs text-[#526d65]">Location</dt>
          <dd className="mt-1 font-medium">{job.is_remote ? 'Remote' : job.area_id === null ? 'Location unavailable' : `Area ${job.area_id}`}</dd>
        </div>
        <div>
          <dt className="text-xs text-[#526d65]">Apply by</dt>
          <dd className="mt-1 font-medium">{formatDate(job.deadline_at)}</dd>
        </div>
      </dl>

      <button
        type="button"
        onClick={() => onOpen(job.id)}
        className="mt-5 inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-[#b8d5ca] px-4 text-sm font-semibold text-[#063830] hover:bg-[#e6f6f1] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]"
      >
        View job and apply
      </button>
    </article>
  )
}

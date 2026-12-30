// One job in the list. The whole card is a link to the detail page.
// To show something new on the card, edit the <dl> section (and add the field to TaskSummary).

import { Link } from 'react-router'
import type { TaskSummary } from '../types'

type JobCardProps = {
  task: TaskSummary
  detailPath: string
}

// 1500000 -> 15,00,000
function formatBudget(amount: number) {
  return new Intl.NumberFormat('en-BD').format(amount)
}

// Turns the date text from the backend into a readable date.
function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf())
    ? 'Deadline not available'
    : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function JobCard({ task, detailPath }: JobCardProps) {
  return (
    <Link
      to={detailPath}
      aria-label={`View details for ${task.title}`}
      className="block h-full rounded-2xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]"
    >
      <article className="flex h-full flex-col rounded-2xl border border-[#d7e2de] bg-white p-5 transition-shadow hover:shadow-lg hover:shadow-[#063830]/5 sm:p-6">
        {/* Badges: category and remote/on-site */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-[#e6f6f1] px-3 py-1 text-xs font-semibold text-[#12684f]">{task.category_name}</span>
          <span className="rounded-full bg-[#f2f6f5] px-3 py-1 text-xs font-medium text-[#526d65]">
            {task.is_remote ? 'Remote' : 'On-site'}
          </span>
        </div>
        {/* Title and short description */}
        <h2 className="mt-4 text-xl font-semibold tracking-tight">{task.title}</h2>
        <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-[#526d65]">{task.summary}</p>

        {/* Details grid: budget, duration, location, apply-by date */}
        <dl className="mt-4 grid flex-1 grid-cols-2 gap-3 border-t border-[#e5ece9] pt-4 text-sm">
          <div>
            <dt className="text-xs text-[#526d65]">Budget</dt>
            <dd className="mt-1 font-semibold">৳{formatBudget(task.budget_taka)}</dd>
          </div>
          <div>
            <dt className="text-xs text-[#526d65]">Duration</dt>
            <dd className="mt-1 font-semibold">{task.duration_value} {task.duration_unit}</dd>
          </div>
          <div>
            <dt className="text-xs text-[#526d65]">Location</dt>
            <dd className="mt-1 font-medium">{task.is_remote ? 'Remote' : [task.area_name, task.district_name].filter(Boolean).join(', ') || 'Location unavailable'}</dd>
          </div>
          <div>
            <dt className="text-xs text-[#526d65]">Apply by</dt>
            <dd className="mt-1 font-medium">{formatDate(task.deadline_at)}</dd>
          </div>
        </dl>

        <span className="mt-5 inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-[#b8d5ca] px-4 text-sm font-semibold text-[#063830]">
          View job details
        </span>
      </article>
    </Link>
  )
}

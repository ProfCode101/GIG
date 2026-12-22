import { Link } from 'react-router'
import { taka, whenShort } from '../service'
import type { ClientSummary } from '../types'

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

/** The three numbers at the top of the client view. */
export function StatCards({ summary }: { summary: ClientSummary }) {
  const cards = [
    {
      label: 'Active projects',
      value: String(summary.active_projects),
      note: `${summary.funded_projects} funded · ${summary.in_progress_projects} in progress`,
      highlight: false,
    },
    {
      label: 'New proposals',
      value: String(summary.new_proposals),
      note: summary.busiest_job ? `${summary.busiest_job.pending} for ${summary.busiest_job.title}` : 'No one is waiting for an answer',
      highlight: false,
    },
    {
      label: 'Protected in escrow',
      value: taka(summary.in_escrow_taka),
      note: `Across ${plural(summary.escrow_jobs.length, 'active project')}`,
      highlight: true,
    },
  ]
  return (
    <dl className="mt-6 grid gap-4 sm:grid-cols-3">
      {cards.map((card) => (
        <div key={card.label} className={`rounded-2xl border p-5 ${card.highlight ? 'border-[#baf3e9] bg-[#c5f3e7]' : 'border-[#d7e2de] bg-white'}`}>
          <dt className="text-xs text-[#526d65]">{card.label}</dt>
          <dd className="mt-2 text-3xl font-semibold tracking-tight">{card.value}</dd>
          <dd className="mt-3 truncate text-xs text-[#526d65]" title={card.note}>{card.note}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Green card: how much money is held, per job, and what has been spent so far. */
export function EscrowOverview({ summary }: { summary: ClientSummary }) {
  return (
    <section aria-labelledby="escrow-title" className="rounded-2xl bg-[#c5f3e7] p-5">
      <p id="escrow-title" className="inline-flex rounded-full bg-white px-2.5 py-1 text-[11px] font-semibold tracking-wide uppercase">
        Escrow overview
      </p>
      <p className="mt-4 text-3xl font-semibold tracking-tight">{taka(summary.in_escrow_taka)}</p>
      <p className="mt-1 text-sm text-[#12684f]">Safely held until you approve the work.</p>
      {summary.escrow_jobs.length > 0 && (
        <ul className="mt-4 space-y-2 text-sm">
          {summary.escrow_jobs.map((job) => (
            <li key={job.job_id}>
              <Link to={`/payments/jobs/${job.job_id}/escrow`} className="flex justify-between gap-3 rounded-lg py-1 hover:underline">
                <span className="truncate" title={job.title}>{job.title}</span>
                <span className="shrink-0 font-semibold">{taka(job.amount_taka)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-4 rounded-xl bg-white p-4 text-sm">
        <div className="flex justify-between gap-3">
          <span className="text-[#526d65]">Total spent</span>
          <span className="font-semibold">{taka(summary.spent_taka)}</span>
        </div>
        <p className="mt-1 text-xs text-[#526d65]">
          On {plural(summary.tasks_completed, 'finished task')} · {plural(summary.tasks_posted, 'task')} posted
        </p>
      </div>
    </section>
  )
}

export function RecentActivity({ summary }: { summary: ClientSummary }) {
  return (
    <section aria-labelledby="activity-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5">
      <h2 id="activity-title" className="font-semibold">Recent activity</h2>
      {summary.activity.length === 0 ? (
        <p className="mt-3 text-sm text-[#526d65]">Nothing yet. Post a job to get started.</p>
      ) : (
        <ol className="mt-3 space-y-3">
          {summary.activity.map((item) => (
            <li key={`${item.kind}-${item.at}-${item.job_id}`}>
              <p className="text-xs text-[#526d65]"><time dateTime={item.at}>{whenShort(item.at)}</time></p>
              <p className="text-sm">{item.text}</p>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

export function BriefTip() {
  return (
    <div className="rounded-2xl bg-[#c5f3e7] p-4 text-sm">
      <p className="font-semibold">A good brief goes a long way</p>
      <p className="mt-1 text-xs text-[#12684f]">Share reference work and clear deliverables to help your collaborator get it right.</p>
    </div>
  )
}

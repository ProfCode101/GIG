import { Link } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { JobProgress } from '../../applicants/components/JobProgress'
import { publicProfilePath } from '../../public-profile'
import { duration, shortDate, taka, workStatusLabel } from '../service'
import type { ActiveWork } from '../types'

export function ActiveWorkCard({ work }: { work: ActiveWork }) {
  return (
    <article className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Your active work</h2>
        <span className="rounded-full bg-[#c5f3e7] px-2.5 py-1 text-xs font-semibold text-[#12684f]">{workStatusLabel[work.status] ?? work.status}</span>
      </div>
      <h3 className="mt-4 text-xl font-semibold break-words">{work.title}</h3>
      <ul aria-label="Job details" className="mt-3 flex flex-wrap gap-2 text-xs">
        <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{work.is_remote ? 'Remote' : (work.area ?? 'On site')}</li>
        <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{duration(work.duration_value, work.duration_unit)}</li>
      </ul>

      <div className="mt-4 flex items-center gap-3">
        <Avatar name={work.client.full_name} photoUrl={null} className="size-10 text-xs" />
        <div className="text-sm">
          <Link to={publicProfilePath(work.client.user_id, 'client')} className="font-semibold hover:underline">
            {work.client.full_name}
          </Link>
          {work.client.verified && <span className="ml-1 text-[#2bad80]" aria-label="verified">✓</span>}
          <p className="text-xs text-[#526d65]">Client{work.due_at ? ` · Due ${shortDate(work.due_at)}` : ''}</p>
        </div>
      </div>

      <JobProgress status={work.status} />

      <div className="mt-5 flex gap-3 rounded-xl bg-[#e6f6f1] p-4 text-sm">
        <span aria-hidden="true" className="mt-0.5 text-[#12684f]">✓</span>
        <div>
          <p className="font-semibold">{taka(work.secured_taka)} is secured for this project</p>
          <p className="text-xs text-[#526d65]">Share your progress and submit the final work from your workspace.</p>
        </div>
      </div>

      <Link
        to={`/payments/jobs/${work.job_id}/escrow`}
        className="mt-5 inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094]"
      >
        → Open workspace
      </Link>
    </article>
  )
}

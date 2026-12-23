import { Link } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { publicProfilePath } from '../../public-profile'
import { duration, statusLabel, taka } from '../service'
import type { MyJob } from '../types'
import { JobProgress } from './JobProgress'

const buttonClass = 'inline-flex min-h-11 items-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1]'

export function JobCard({ job }: { job: MyJob }) {
  return (
    <article className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="rounded-full bg-[#e6f6f1] px-2.5 py-1 text-xs font-semibold text-[#12684f]">{statusLabel(job.status)}</span>
        {job.category && <span className="text-xs text-[#526d65]">{job.category}</span>}
      </div>
      <h2 className="mt-3 text-xl font-semibold break-words">{job.title}</h2>
      <ul aria-label="Job details" className="mt-3 flex flex-wrap gap-2 text-xs">
        <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{job.is_remote ? 'Remote' : (job.area ?? 'On site')}</li>
        <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{duration(job.duration_value, job.duration_unit)}</li>
      </ul>
      <JobProgress status={job.status} />

      {job.hired_worker && (
        <div className="mt-4 flex items-center gap-3 rounded-xl bg-[#f2f6f5] p-3">
          <Avatar name={job.hired_worker.full_name} photoUrl={null} className="size-9 text-xs" />
          <p className="text-sm">
            <Link to={publicProfilePath(job.hired_worker.user_id, 'worker')} className="font-semibold hover:underline">
              {job.hired_worker.full_name}
            </Link>{' '}
            <span className="text-[#526d65]">{['completed', 'payment_released'].includes(job.status) ? 'did this job' : 'is working on this'}</span>
          </p>
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-end justify-between gap-3 border-t border-[#e6eeeb] pt-4">
        <div>
          <p className="text-xl font-semibold">{taka(job.budget_taka)}</p>
          <p className="text-xs text-[#526d65]">
            {job.total_applicants} proposal{job.total_applicants === 1 ? '' : 's'}
            {job.status === 'funded' && job.pending_applicants > 0 && ' · Ready to hire'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {job.status === 'posted' && <Link to={`/payments/jobs/${job.id}`} className={buttonClass}>Fund this job</Link>}
          {job.total_applicants > 0 && (
            <Link to={`/client/jobs/${job.id}/applicants`} className={buttonClass}>
              {job.status === 'funded' ? 'View proposals' : 'View applicants'}
            </Link>
          )}
          {!['posted', 'funded', 'cancelled'].includes(job.status) && (
            <Link to={`/payments/jobs/${job.id}/escrow`} className={buttonClass}>Open workspace</Link>
          )}
        </div>
      </div>
    </article>
  )
}

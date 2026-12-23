import { useState } from 'react'
import { Link } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { Button } from '../../../shared/components/Button'
import { publicProfilePath } from '../../public-profile'
import { duration, taka } from '../service'
import type { Applicant, MyJob } from '../types'

type Props = {
  applicant: Applicant
  job: MyJob
  others: number
  hiring: boolean
  onHire: (applicant: Applicant) => void
}

export function ApplicantCard({ applicant, job, others, hiring, onHire }: Props) {
  const [confirming, setConfirming] = useState(false)
  const refund = job.budget_taka - applicant.price_taka
  const first = applicant.full_name.split(' ')[0]

  return (
    <article className={`rounded-2xl border bg-white p-6 ${applicant.status === 'accepted' ? 'border-[#2bad80]' : 'border-[#d7e2de]'}`}>
      <div className="flex items-start gap-3">
        <Avatar name={applicant.full_name} photoUrl={null} className="size-11 text-sm" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold">
            {applicant.full_name}
            {applicant.verified && <span className="ml-1 text-[#12684f]" title="Identity verified">✓</span>}
          </p>
          <p className="text-xs text-[#526d65]">
            {applicant.verified ? 'Verified worker' : 'Not verified yet'}
            {' · '}
            {applicant.rating_count
              ? `★ ${applicant.rating_average?.toFixed(1)} · ${applicant.rating_count} review${applicant.rating_count === 1 ? '' : 's'}`
              : 'New on GIG'}
            {' · '}
            {applicant.completed_tasks} completed task{applicant.completed_tasks === 1 ? '' : 's'}
          </p>
        </div>
        {applicant.status === 'accepted' && <span className="rounded-full bg-[#2bad80] px-2.5 py-1 text-xs font-semibold text-[#032f26]">Hired</span>}
        {applicant.status === 'rejected' && <span className="rounded-full bg-[#f2f6f5] px-2.5 py-1 text-xs font-semibold text-[#526d65]">Not selected</span>}
      </div>

      <p className="mt-4 text-sm leading-6 whitespace-pre-line text-[#203c35]">{applicant.message}</p>

      <ul aria-label="Details" className="mt-3 flex flex-wrap gap-2 text-xs">
        <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{job.is_remote ? 'Remote' : (job.area ?? 'On site')}</li>
        <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{duration(applicant.delivery_value, applicant.delivery_unit)}</li>
        {applicant.skills.map((skill) => (
          <li key={skill} className="rounded-full bg-[#f2f6f5] px-2.5 py-1 font-semibold">{skill}</li>
        ))}
      </ul>

      <div className="mt-5 flex flex-wrap items-end justify-between gap-3 border-t border-[#e6eeeb] pt-4">
        <div>
          <p className="text-xl font-semibold">{taka(applicant.price_taka)}</p>
          <p className="text-xs text-[#526d65]">Delivery in {duration(applicant.delivery_value, applicant.delivery_unit)}</p>
        </div>
        <div className="flex items-center gap-3">
          <Link to={publicProfilePath(applicant.worker_id, 'worker')} className="text-sm font-semibold hover:underline">
            View profile
          </Link>
          {applicant.can_hire && !confirming && (
            <Button className="min-h-11 py-2" disabled={hiring} onClick={() => setConfirming(true)}>Hire</Button>
          )}
        </div>
      </div>

      {!applicant.verified && applicant.status === 'pending' && (
        <p className="mt-3 text-xs text-[#526d65]">{first} can be hired once an admin has verified their identity.</p>
      )}

      {confirming && (
        <div role="group" aria-label={`Confirm hiring ${applicant.full_name}`} className="mt-4 rounded-xl bg-[#e6f6f1] p-4 text-sm">
          <p className="font-semibold">Hire {applicant.full_name} for {taka(applicant.price_taka)}?</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-[#203c35]">
            <li>{taka(applicant.price_taka)} stays safely in escrow until you approve the work.</li>
            {refund > 0 && <li>The other {taka(refund)} of your budget goes back to you.</li>}
            {others > 0 && <li>The other {others} applicant{others === 1 ? '' : 's'} will be told this job is closed.</li>}
          </ul>
          <div className="mt-3 flex gap-2">
            <Button className="min-h-11 py-2" disabled={hiring} onClick={() => onHire(applicant)}>
              {hiring ? 'Hiring…' : `Yes, hire ${first}`}
            </Button>
            <Button variant="secondary" className="min-h-11 py-2" disabled={hiring} onClick={() => setConfirming(false)}>Cancel</Button>
          </div>
        </div>
      )}
    </article>
  )
}

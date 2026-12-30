// NOT USED anywhere in the app. The real detail view is pages/JobDetailPage.tsx.

import { useJobDetail } from '../hooks'
import { OfferForm } from '../../offers'

type JobDetailModalProps = {
  jobId: string
  onClose: () => void
  onApplied: () => void
}

function formatBudget(amount: number) {
  return new Intl.NumberFormat('en-BD').format(amount)
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf())
    ? 'Not available'
    : date.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
}

export function JobDetailModal({ jobId, onClose, onApplied }: JobDetailModalProps) {
  const { job, loading, error, refresh } = useJobDetail(jobId)

  function handleApplied() {
    refresh()
    onApplied()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-[#032f26]/55 p-0 sm:items-center sm:p-6" role="presentation">
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="job-detail-title"
        className="max-h-[92dvh] w-full max-w-2xl overflow-y-auto rounded-t-3xl bg-[#f7faf9] p-5 shadow-2xl sm:rounded-3xl sm:p-8"
      >
        <div className="flex items-start justify-between gap-5">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#12684f]">Job details</p>
            <h2 id="job-detail-title" className="mt-2 text-2xl font-semibold tracking-tight">Job</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Close job details" className="grid size-10 shrink-0 place-items-center rounded-full border border-[#d7e2de] bg-white text-xl hover:bg-[#e6f6f1]">
            ×
          </button>
        </div>

        {loading && <p role="status" className="mt-8 text-sm text-[#526d65]">Loading job details…</p>}
        {error && <p role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-sm text-red-800">{error}</p>}
        {job && (
          <>
            <div className="mt-5 flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[#e6f6f1] px-3 py-1 text-xs font-semibold text-[#12684f]">Category {job.category_id}</span>
              <span className="rounded-full bg-white px-3 py-1 text-xs font-medium text-[#526d65]">{job.is_remote ? 'Remote' : 'On-site'}</span>
              <span className="rounded-full bg-white px-3 py-1 text-xs font-medium text-[#526d65]">Apply by {formatDate(job.deadline_at)}</span>
            </div>
            <h3 className="mt-4 text-2xl font-semibold">{job.title}</h3>
            <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm text-[#526d65]">
              <span><strong className="text-[#063830]">Budget:</strong> ৳{formatBudget(job.budget_tk)}</span>
              <span><strong className="text-[#063830]">Duration:</strong> {job.duration_value} {job.duration_unit}</span>
              <span><strong className="text-[#063830]">Location:</strong> {job.is_remote ? 'Remote' : job.area_id === null ? 'Location unavailable' : `Area ${job.area_id}${job.district_id === null ? '' : `, district ${job.district_id}`}`}</span>
              <span><strong className="text-[#063830]">Status:</strong> {job.status}</span>
            </div>
            <p className="mt-6 whitespace-pre-wrap text-sm leading-relaxed text-[#435f57]">{job.description}</p>
            {job.skill_ids.length > 0 && (
              <div className="mt-6">
                <h4 className="text-sm font-semibold">Skills</h4>
                <ul className="mt-2 flex flex-wrap gap-2">
                  {job.skill_ids.map((skillId) => (
                    <li key={skillId} className="rounded-full border border-[#d7e2de] bg-white px-3 py-1.5 text-xs text-[#435f57]">Skill {skillId}</li>
                  ))}
                </ul>
              </div>
            )}
            {job.status === 'posted' ? (
              <OfferForm jobId={job.id} budgetTaka={job.budget_tk} onSubmitted={handleApplied} />
            ) : (
              <p role="status" className="mt-7 rounded-xl bg-[#e6f6f1] p-4 text-sm text-[#12684f]">This job is no longer accepting offers.</p>
            )}
          </>
        )}
      </section>
    </div>
  )
}

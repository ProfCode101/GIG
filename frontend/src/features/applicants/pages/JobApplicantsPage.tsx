import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { hireApplicant } from '../api'
import { ApplicantCard } from '../components/ApplicantCard'
import { JobProgress } from '../components/JobProgress'
import { useJobApplicants } from '../hooks'
import { statusLabel, taka } from '../service'
import type { Applicant } from '../types'

export function JobApplicantsPage() {
  const { jobId = '' } = useParams()
  const { data, error, loading, replace } = useJobApplicants(jobId)
  const [hiring, setHiring] = useState(false)
  const [hireError, setHireError] = useState('')
  const [hired, setHired] = useState<{ name: string; notified: number } | null>(null)

  async function hire(applicant: Applicant) {
    setHiring(true)
    setHireError('')
    try {
      const result = await hireApplicant(jobId, applicant.proposal_id)
      replace(result)
      setHired({ name: applicant.full_name, notified: result.notified })
    } catch (cause) {
      setHireError(errorMessage(cause))
    } finally {
      setHiring(false)
    }
  }

  const pending = data?.applicants.filter((a) => a.status === 'pending') ?? []

  return (
    <div className="mx-auto max-w-4xl">
      <Link to="/client/jobs" className="text-sm font-semibold text-[#12684f] hover:underline">← Back to your jobs</Link>
      {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{error}</p>}
      {loading && !data && !error && <p role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading applicants…</p>}

      {data && (
        <>
          <section className="mt-4 rounded-2xl border border-[#d7e2de] bg-white p-6">
            <span className="rounded-full bg-[#e6f6f1] px-2.5 py-1 text-xs font-semibold text-[#12684f]">{statusLabel(data.job.status)}</span>
            <h1 className="mt-3 text-2xl font-semibold break-words">{data.job.title}</h1>
            <p className="mt-1 text-sm text-[#526d65]">Budget {taka(data.job.budget_taka)} · {data.job.total_applicants} proposal{data.job.total_applicants === 1 ? '' : 's'}</p>
            <JobProgress status={data.job.status} />
          </section>

          {hired && (
            <div role="status" className="mt-5 rounded-xl bg-[#c5f3e7] p-4 text-sm">
              <strong>You hired {hired.name}.</strong>{' '}
              {hired.notified > 1
                ? `They and the ${hired.notified - 1} other applicant${hired.notified === 2 ? '' : 's'} have been notified.`
                : 'They have been notified.'}{' '}
              <Link to={`/payments/jobs/${jobId}/escrow`} className="font-semibold underline">Open the workspace</Link>
            </div>
          )}
          {hireError && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{hireError}</p>}
          {!hired && data.hiring_closed_reason && (
            <p className="mt-5 rounded-xl bg-[#f2f6f5] p-4 text-sm text-[#203c35]">
              {data.hiring_closed_reason}
              {data.job.status === 'posted' && <> · <Link to={`/payments/jobs/${jobId}`} className="font-semibold underline">Fund this job</Link></>}
            </p>
          )}

          <section aria-labelledby="applicants-title" className="mt-8">
            <h2 id="applicants-title" className="text-xl font-semibold">Meet your next collaborator.</h2>
            <p className="mt-1 text-sm text-[#526d65]">
              {data.applicants.length
                ? `${data.applicants.length} proposal${data.applicants.length === 1 ? '' : 's'} received. Open a profile to see their reviews and past work.`
                : 'No proposals yet. Verified workers can apply while the job is open.'}
            </p>
            <div className="mt-4 space-y-4">
              {data.applicants.map((applicant) => (
                <ApplicantCard
                  key={applicant.proposal_id}
                  applicant={applicant}
                  job={data.job}
                  others={pending.length - 1}
                  hiring={hiring}
                  onHire={(chosen) => void hire(chosen)}
                />
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  )
}

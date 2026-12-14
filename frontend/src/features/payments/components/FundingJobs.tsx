import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiGet, errorMessage } from '../../../shared/api/apiClient'

export function FundingJobs({ worker = false }: { worker?: boolean }) {
  const [jobs, setJobs] = useState<{ id: string; title: string; status: string }[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    apiGet<typeof jobs>(worker ? '/payments/worker-jobs' : '/payments/mine').then(value => { if (active) setJobs(value) }).catch(e => { if (active) setError(errorMessage(e)) })
    return () => { active = false }
  }, [worker])
  return <div className="mt-6 border-t border-[#d7e2de] pt-5">
    <h2 className="text-lg font-semibold">Your jobs and escrow</h2>
    {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
    <ul className="mt-3 space-y-3">{jobs.map(job => <li key={job.id} className="flex items-center justify-between gap-3 text-sm">
      <span>{job.title} <span className="text-[#526d65]">({job.status.replaceAll('_', ' ')})</span></span>
      <Link className="font-semibold text-[#12684f] underline" to={`/payments/jobs/${job.id}${job.status === 'posted' ? '' : '/escrow'}`}>{job.status === 'posted' ? 'Fund job' : 'Open workspace'}</Link>
    </li>)}</ul>
  </div>
}

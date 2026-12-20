import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { apiGet, apiPost, errorMessage } from '../../../shared/api/apiClient'
import { JobModerationStatus } from './JobModerationStatus'

type DashboardJob = {
  id: string; title: string; status: string
  moderation_status?: 'good' | 'suspicious' | 'bad' | null
  moderation_state?: string; moderation_reason?: string | null; moderation_configured?: boolean
}

export function FundingJobs({ worker = false }: { worker?: boolean }) {
  const [jobs, setJobs] = useState<DashboardJob[]>([])
  const [error, setError] = useState('')
  const [retrying, setRetrying] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    const controller = new AbortController()
    const load = () => apiGet<DashboardJob[]>(worker ? '/payments/worker-jobs' : '/payments/mine', controller.signal)
      .then(value => { if (active) { setJobs(value); setError('') } })
      .catch(e => { if (active) setError(errorMessage(e)) })
    void load()
    const timer = window.setInterval(load, 5000)
    return () => { active = false; controller.abort(); window.clearInterval(timer) }
  }, [worker, attempt])
  async function retry(id: string) {
    setRetrying(id)
    try { await apiPost(`/payments/jobs/${id}/retry-moderation`); setAttempt(value => value + 1) }
    catch (e) { setError(errorMessage(e)) }
    finally { setRetrying(null) }
  }
  return <div className="mt-6 border-t border-[#d7e2de] pt-5">
    <h2 className="text-lg font-semibold">Your jobs and escrow</h2>
    {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
    <ul className="mt-3 space-y-4">{jobs.map(job => <li key={job.id} className="flex items-start justify-between gap-3 text-sm">
      <div className="min-w-0"><span>{job.title} <span className="text-[#526d65]">({job.status.replaceAll('_', ' ')})</span></span>
        {!worker && <JobModerationStatus status={job.moderation_status} state={job.moderation_state} reason={job.moderation_reason} configured={job.moderation_configured} retrying={retrying === job.id} onRetry={() => void retry(job.id)} />}
      </div>
      <Link className="shrink-0 font-semibold text-[#12684f] underline" to={`/payments/jobs/${job.id}${job.status === 'posted' ? '' : '/escrow'}`}>{job.status === 'posted' ? 'Fund job' : 'Open workspace'}</Link>
    </li>)}</ul>
  </div>
}

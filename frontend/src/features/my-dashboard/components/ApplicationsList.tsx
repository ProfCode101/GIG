import { useState } from 'react'
import { Link } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { withdrawApplication } from '../api'
import { applicationLabel, duration, taka } from '../service'
import type { Application } from '../types'

const chipClass: Record<string, string> = {
  pending: 'bg-[#c5f3e7] text-[#12684f]',
  accepted: 'bg-[#03332b] text-white',
  rejected: 'bg-[#f2f6f5] text-[#526d65]',
}

function ApplicationRow({ application, onWithdrawn }: { application: Application; onWithdrawn: () => void }) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function withdraw() {
    setBusy(true)
    setError('')
    try {
      await withdrawApplication(application.id)
      onWithdrawn()
    } catch (cause) {
      setError(errorMessage(cause))
      setBusy(false)
    }
  }

  return (
    <li className="border-t border-[#e6eeeb] py-5 first:border-t-0 first:pt-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <Link to={`/tasks/${application.job_id}`} className="font-semibold break-words hover:underline">{application.title}</Link>
          <ul aria-label="Job details" className="mt-2 flex flex-wrap gap-2 text-xs">
            <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{application.is_remote ? 'Remote' : (application.area ?? 'On site')}</li>
            <li className="rounded-full border border-[#d7e2de] px-2.5 py-1">{duration(application.duration_value, application.duration_unit)}</li>
          </ul>
          <p className="mt-2 text-sm">Your bid <span className="font-semibold">{taka(application.bid_taka)}</span></p>
          {application.status === 'rejected' && application.rejection_reason === 'another_worker_hired' && (
            <p className="mt-1 text-xs text-[#526d65]">The client hired someone else for this job.</p>
          )}
        </div>
        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${chipClass[application.status] ?? chipClass.rejected}`}>
          {applicationLabel[application.status] ?? application.status}
        </span>
      </div>

      {application.status === 'pending' && !confirming && (
        <button type="button" onClick={() => setConfirming(true)} className="mt-3 rounded-lg px-2 py-1 text-sm font-semibold text-red-700 hover:bg-red-50">
          Withdraw application
        </button>
      )}
      {confirming && (
        <div role="group" aria-label="Confirm withdrawal" className="mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-sm">
          <p>Withdraw your application? The client will no longer see it.</p>
          <div className="mt-2 flex gap-2">
            <button type="button" disabled={busy} onClick={() => void withdraw()} className="rounded-lg bg-red-700 px-3 py-1.5 font-semibold text-white disabled:opacity-60">
              {busy ? 'Withdrawing…' : 'Yes, withdraw'}
            </button>
            <button type="button" disabled={busy} onClick={() => setConfirming(false)} className="rounded-lg border border-[#d7e2de] bg-white px-3 py-1.5 font-semibold">
              Keep it
            </button>
          </div>
          {error && <p role="alert" className="mt-2 text-red-800">{error}</p>}
        </div>
      )}
    </li>
  )
}

export function ApplicationsList({ applications, pending, onChanged }: { applications: Application[]; pending: number; onChanged: () => void }) {
  return (
    <section aria-labelledby="applications-title" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="applications-title" className="text-lg font-semibold">Your applications</h2>
        <span className="rounded-full bg-[#f2f6f5] px-2.5 py-1 text-xs font-semibold">{pending} pending</span>
      </div>
      {applications.length === 0 ? (
        <p className="mt-4 text-sm text-[#526d65]">
          You haven’t applied to anything yet. <Link to="/tasks" className="font-semibold text-[#12684f] underline">Find a GIG</Link>
        </p>
      ) : (
        <ul className="mt-5">{applications.map((a) => <ApplicationRow key={a.id} application={a} onWithdrawn={onChanged} />)}</ul>
      )}
    </section>
  )
}

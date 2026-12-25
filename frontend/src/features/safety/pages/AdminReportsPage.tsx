import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { decideReport, listReports } from '../api'
import { AdminTabs } from '../components/AdminTabs'
import { ChatEvidence } from '../components/ChatEvidence'
import { SuspendDialog } from '../components/SuspendDialog'
import { useLoad } from '../hooks'
import { dateTime, reasonLabel } from '../service'
import type { AdminReport, ReportStatus } from '../types'

const statusTabs: { status: ReportStatus; label: string }[] = [
  { status: 'open', label: 'Waiting for review' },
  { status: 'resolved', label: 'Action taken' },
  { status: 'dismissed', label: 'Dismissed' },
]

const smallButton =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

function isStatus(value: string | null): value is ReportStatus {
  return statusTabs.some((tab) => tab.status === value)
}

export function AdminReportsPage() {
  const [params, setParams] = useSearchParams()
  const status: ReportStatus = isStatus(params.get('status')) ? (params.get('status') as ReportStatus) : 'open'
  const reports = useLoad(`reports|${status}`, (signal) => listReports(status, signal))
  const data = reports.data

  return (
    <section aria-labelledby="reports-title">
      <AdminTabs />
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#03332b] px-3 py-1.5 text-xs font-semibold tracking-wide text-white uppercase">Admin panel</span>
          <h1 id="reports-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Member reports</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">
            Members report each other from the ⋮ menu on a profile or from a job chat. Close each report with a note, and suspend the account if needed.
          </p>
        </div>
        <button type="button" onClick={reports.reload} disabled={reports.loading} className={smallButton}>Refresh</button>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-3" role="tablist" aria-label="Report status">
        {statusTabs.map((tab) => {
          const active = tab.status === status
          return (
            <button
              key={tab.status}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setParams(new URLSearchParams({ status: tab.status }))}
              className={`rounded-2xl border p-4 text-left ${active ? 'border-[#03332b] bg-[#03332b] text-white' : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'}`}
            >
              <span className={`block text-xs font-semibold tracking-wide uppercase ${active ? 'text-[#baf3e9]' : 'text-[#526d65]'}`}>{tab.label}</span>
              <span className="mt-1 block text-3xl font-semibold">{data?.counts[tab.status] ?? '–'}</span>
            </button>
          )
        })}
      </div>

      {reports.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{reports.error}</p>}

      {!data ? (
        <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading reports…</div>
      ) : data.items.length === 0 ? (
        <div className="mt-5 rounded-2xl border border-dashed border-[#d7e2de] bg-white p-10 text-center">
          <p className="font-semibold">{status === 'open' ? 'All caught up' : 'Nothing here'}</p>
          <p className="mt-1 text-sm text-[#526d65]">{status === 'open' ? 'No reports are waiting for review.' : 'No reports with this status yet.'}</p>
        </div>
      ) : (
        <ul className={`mt-5 grid gap-4 ${reports.loading ? 'opacity-60' : ''}`}>
          {data.items.map((report) => <ReportCard key={report.id} report={report} onChanged={reports.reload} />)}
        </ul>
      )}
    </section>
  )
}

function ReportCard({ report, onChanged }: { report: AdminReport; onChanged: () => void }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [suspending, setSuspending] = useState(false)
  const open = report.status === 'open'
  const alreadySuspended = report.reported.account_status === 'suspended'

  async function decide(decision: 'resolved' | 'dismissed') {
    if (note.trim().length < 3) return setError('Write a short note about what you decided.')
    setBusy(true)
    setError('')
    try {
      await decideReport(report.id, decision, note.trim())
      onChanged()
    } catch (cause) {
      setError(errorMessage(cause))
      setBusy(false)
    }
  }

  return (
    <li className="rounded-2xl border border-[#d7e2de] bg-white p-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-800">⚑ {reasonLabel(report.reason)}</span>
        {report.source === 'chat' && <span className="rounded-full bg-[#e6f6f1] px-2.5 py-1 text-xs font-semibold text-[#12684f]">💬 Chat</span>}
        <span className="text-xs text-[#526d65]">Reported {dateTime(report.created_at)}</span>
        {report.reports_against_reported > 1 && (
          <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-900">{report.reports_against_reported} reports about this member</span>
        )}
      </div>

      <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-xs font-semibold text-[#526d65] uppercase">Reported member</dt>
          <dd className="mt-1">
            <Link to={`/profiles/${report.reported.user_id}`} className="font-semibold hover:underline">{report.reported.full_name}</Link>
            {alreadySuspended && <span className="ml-2 rounded-full bg-red-700 px-2 py-0.5 text-xs font-semibold text-white">Suspended</span>}
            <span className="block text-xs text-[#526d65]">{report.reported.email}</span>
          </dd>
        </div>
        <div>
          <dt className="text-xs font-semibold text-[#526d65] uppercase">Reported by</dt>
          <dd className="mt-1">
            <Link to={`/profiles/${report.reporter.user_id}`} className="font-semibold hover:underline">{report.reporter.full_name}</Link>
            <span className="block text-xs text-[#526d65]">{report.reporter.email}</span>
          </dd>
        </div>
      </dl>
      {report.job_title && <p className="mt-3 text-sm"><span className="text-[#526d65]">Related task:</span> <strong>{report.job_title}</strong></p>}
      <p className="mt-3 rounded-xl bg-[#f2f6f5] p-4 text-sm leading-6 whitespace-pre-line">{report.details}</p>
      {report.source === 'chat' && <ChatEvidence report={report} onChanged={onChanged} />}

      {open ? (
        <div className="mt-4">
          <label className="block text-sm font-semibold">
            Your note
            <textarea
              value={note}
              onChange={(event) => setNote(event.target.value)}
              maxLength={2000}
              rows={2}
              placeholder="What did you check and decide?"
              className="mt-2 w-full rounded-xl border border-[#d7e2de] p-3 text-sm font-normal outline-none focus:border-[#137a59]"
            />
          </label>
          {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
          <div className="mt-3 flex flex-wrap gap-3">
            <button type="button" disabled={busy || alreadySuspended} onClick={() => setSuspending(true)} className="inline-flex min-h-10 items-center rounded-xl bg-red-700 px-4 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-50">
              Suspend {report.reported.full_name.split(' ')[0]}
            </button>
            <button type="button" disabled={busy} onClick={() => void decide('resolved')} className={smallButton}>Mark as handled</button>
            <button type="button" disabled={busy} onClick={() => void decide('dismissed')} className={smallButton}>Dismiss</button>
          </div>
        </div>
      ) : (
        <p className="mt-4 text-sm text-[#526d65]">
          {report.status === 'resolved' ? 'Action taken' : 'Dismissed'} by {report.handled_by_name ?? 'an admin'} on {dateTime(report.handled_at)}
          {report.handling_note && <span className="mt-1 block text-[#203c35]">“{report.handling_note}”</span>}
        </p>
      )}

      {suspending && (
        <SuspendDialog
          userId={report.reported.user_id}
          fullName={report.reported.full_name}
          reportId={report.id}
          suggestedReason={note.trim()}
          onClose={() => setSuspending(false)}
          onSuspended={() => { setSuspending(false); onChanged() }}
        />
      )}
    </li>
  )
}

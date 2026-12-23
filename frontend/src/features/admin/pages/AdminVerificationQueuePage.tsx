import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { AdminTabs } from '../../safety'
import { StatusBadge } from '../components/StatusBadge'
import { useVerificationQueue } from '../hooks'
import { formatDate, formatScore, rejectionLabel, statusTabs } from '../service'
import type { QueueItem, VerificationStatus } from '../types'

const smallButton =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

function isStatus(value: string | null): value is VerificationStatus {
  return statusTabs.some((tab) => tab.status === value)
}

export function AdminVerificationQueuePage() {
  const [params, setParams] = useSearchParams()
  const status: VerificationStatus = isStatus(params.get('status')) ? (params.get('status') as VerificationStatus) : 'pending'
  const search = params.get('q') ?? ''
  const offset = Math.max(0, Number(params.get('offset')) || 0)
  const [searchInput, setSearchInput] = useState(search)
  const queue = useVerificationQueue(status, search, offset)

  function update(next: { status?: VerificationStatus; q?: string; offset?: number }) {
    const merged = { status, q: search, offset: 0, ...next }
    const query = new URLSearchParams({ status: merged.status })
    if (merged.q) query.set('q', merged.q)
    if (merged.offset) query.set('offset', String(merged.offset))
    setParams(query)
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    update({ q: searchInput.trim() })
  }

  const data = queue.data
  const page = data ? Math.floor(data.offset / data.limit) + 1 : 1
  const pages = data ? Math.max(1, Math.ceil(data.total / data.limit)) : 1

  return (
    <section aria-labelledby="admin-title">
      <AdminTabs />
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#03332b] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-white">Admin panel</span>
          <h1 id="admin-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Identity verification</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">
            Review new members’ national ID and selfie. Only approved members can post or apply for tasks.
          </p>
        </div>
        <button type="button" onClick={queue.reload} disabled={queue.loading} className={smallButton}>Refresh</button>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" role="tablist" aria-label="Verification status">
        {statusTabs.map((tab) => {
          const active = tab.status === status
          return (
            <button
              key={tab.status}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => update({ status: tab.status, q: '' })}
              className={`rounded-2xl border p-4 text-left transition ${active ? 'border-[#03332b] bg-[#03332b] text-white' : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'}`}
            >
              <span className={`block text-xs font-semibold uppercase tracking-wide ${active ? 'text-[#baf3e9]' : 'text-[#526d65]'}`}>{tab.label}</span>
              <span className="mt-1 block text-3xl font-semibold">{data?.counts[tab.status] ?? '–'}</span>
            </button>
          )
        })}
      </div>

      <form onSubmit={handleSearch} className="mt-6 flex flex-wrap gap-3" role="search">
        <label htmlFor="admin-search" className="sr-only">Search by name, email or phone</label>
        <input
          id="admin-search"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder="Search by name, email or phone"
          className="min-h-11 min-w-0 flex-1 rounded-xl border border-[#d7e2de] bg-white px-4 text-sm outline-none focus:border-[#137a59]"
        />
        <button type="submit" className={smallButton}>Search</button>
        {search && <button type="button" className={smallButton} onClick={() => { setSearchInput(''); update({ q: '' }) }}>Clear</button>}
      </form>

      {queue.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{queue.error}</p>}

      {queue.loading && !data ? (
        <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading requests…</div>
      ) : data && data.items.length === 0 ? (
        <div className="mt-5 rounded-2xl border border-dashed border-[#d7e2de] bg-white p-10 text-center">
          <p className="font-semibold">{status === 'pending' ? 'All caught up' : 'Nobody here'}</p>
          <p className="mt-1 text-sm text-[#526d65]">
            {search ? 'No one matches your search.' : status === 'pending' ? 'No one is waiting for review right now.' : 'There are no members with this status.'}
          </p>
        </div>
      ) : data ? (
        <ul className={`mt-5 grid gap-3 ${queue.loading ? 'opacity-60' : ''}`}>
          {data.items.map((item) => <QueueRow key={item.user_id} item={item} />)}
        </ul>
      ) : null}

      {data && data.total > data.limit && (
        <nav aria-label="Pages" className="mt-6 flex items-center justify-between gap-4 text-sm">
          <button type="button" className={smallButton} disabled={offset === 0} onClick={() => update({ offset: Math.max(0, offset - data.limit) })}>Previous</button>
          <span className="text-[#526d65]">Page {page} of {pages}</span>
          <button type="button" className={smallButton} disabled={offset + data.limit >= data.total} onClick={() => update({ offset: offset + data.limit })}>Next</button>
        </nav>
      )}
    </section>
  )
}

function QueueRow({ item }: { item: QueueItem }) {
  return (
    <li>
      <Link
        to={`/admin/verifications/${item.user_id}`}
        className="flex flex-col gap-4 rounded-2xl border border-[#d7e2de] bg-white p-5 hover:border-[#2bad80] hover:shadow-sm sm:flex-row sm:items-center"
      >
        <Avatar name={item.full_name} photoUrl={null} className="size-12 shrink-0 text-sm text-[#063830]" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-semibold">{item.full_name}</p>
            <StatusBadge status={item.verification_status} />
            {item.roles.map((role) => (
              <span key={role} className="rounded-full border border-[#d7e2de] px-2 py-0.5 text-xs capitalize text-[#435f57]">{role === 'worker' ? 'Gig worker' : role}</span>
            ))}
            {item.flag_duplicate && <span className="rounded-full bg-red-700 px-2 py-0.5 text-xs font-semibold text-white">⚠ NID already used</span>}
          </div>
          <p className="mt-1 truncate text-sm text-[#526d65]">{item.email} · {item.phone}</p>
        </div>
        <dl className="grid shrink-0 grid-cols-2 gap-x-6 gap-y-1 text-xs sm:text-right">
          {item.verification_status === 'not_submitted' ? (
            <>
              <dt className="text-[#526d65]">Registered</dt>
              <dd>{formatDate(item.registered_at)}</dd>
            </>
          ) : (
            <>
              <dt className="text-[#526d65]">Submitted</dt>
              <dd>{formatDate(item.submitted_at)}</dd>
              <dt className="text-[#526d65]">Face match</dt>
              <dd className={item.face_match_result === 'no_match' ? 'font-semibold text-red-700' : ''}>{formatScore(item.face_match_score)}</dd>
            </>
          )}
          {item.verification_status === 'rejected' && (
            <>
              <dt className="text-[#526d65]">Reason</dt>
              <dd>{rejectionLabel(item.rejection_reason_code)}</dd>
            </>
          )}
        </dl>
        <span aria-hidden="true" className="hidden text-xl text-[#526d65] sm:block">›</span>
      </Link>
    </li>
  )
}

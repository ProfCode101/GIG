import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { errorMessage } from '../../../shared/api/apiClient'
import { listMembers, reactivateMember } from '../api'
import { AdminTabs } from '../components/AdminTabs'
import { SuspendDialog } from '../components/SuspendDialog'
import { useLoad } from '../hooks'
import { dateTime } from '../service'
import type { AccountStatus, AdminMember } from '../types'

const smallButton =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

const tabs: { status: AccountStatus | null; label: string }[] = [
  { status: null, label: 'All members' },
  { status: 'active', label: 'Active' },
  { status: 'suspended', label: 'Suspended' },
]

export function AdminMembersPage() {
  const [params, setParams] = useSearchParams()
  const asked = params.get('status')
  const status: AccountStatus | null = asked === 'active' || asked === 'suspended' ? asked : null
  const search = params.get('q') ?? ''
  const [searchInput, setSearchInput] = useState(search)
  const members = useLoad(`members|${status}|${search}`, (signal) => listMembers(status, search, signal))
  const data = members.data

  function update(next: { status?: AccountStatus | null; q?: string }) {
    const merged = { status, q: search, ...next }
    const query = new URLSearchParams()
    if (merged.status) query.set('status', merged.status)
    if (merged.q) query.set('q', merged.q)
    setParams(query)
  }

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    update({ q: searchInput.trim() })
  }

  const counts = data?.counts
  const count = (tab: AccountStatus | null) => (counts ? (tab ? counts[tab] : counts.active + counts.suspended) : '–')

  return (
    <section aria-labelledby="members-title">
      <AdminTabs />
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#03332b] px-3 py-1.5 text-xs font-semibold tracking-wide text-white uppercase">Admin panel</span>
          <h1 id="members-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Members</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">
            Suspend accounts that break GIG’s rules, and reactivate them when the problem is fixed. Members with open reports are listed first.
          </p>
        </div>
        <button type="button" onClick={members.reload} disabled={members.loading} className={smallButton}>Refresh</button>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-3" role="tablist" aria-label="Account status">
        {tabs.map((tab) => {
          const active = tab.status === status
          return (
            <button
              key={tab.label}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => update({ status: tab.status })}
              className={`rounded-2xl border p-4 text-left ${active ? 'border-[#03332b] bg-[#03332b] text-white' : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'}`}
            >
              <span className={`block text-xs font-semibold tracking-wide uppercase ${active ? 'text-[#baf3e9]' : 'text-[#526d65]'}`}>{tab.label}</span>
              <span className="mt-1 block text-3xl font-semibold">{count(tab.status)}</span>
            </button>
          )
        })}
      </div>

      <form onSubmit={handleSearch} className="mt-6 flex flex-wrap gap-3" role="search">
        <label htmlFor="member-search" className="sr-only">Search by name, email or phone</label>
        <input
          id="member-search"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder="Search by name, email or phone"
          className="min-h-11 min-w-0 flex-1 rounded-xl border border-[#d7e2de] bg-white px-4 text-sm outline-none focus:border-[#137a59]"
        />
        <button type="submit" className={smallButton}>Search</button>
        {search && <button type="button" className={smallButton} onClick={() => { setSearchInput(''); update({ q: '' }) }}>Clear</button>}
      </form>

      {members.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{members.error}</p>}

      {!data ? (
        <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading members…</div>
      ) : data.items.length === 0 ? (
        <div className="mt-5 rounded-2xl border border-dashed border-[#d7e2de] bg-white p-10 text-center">
          <p className="font-semibold">Nobody here</p>
          <p className="mt-1 text-sm text-[#526d65]">{search ? 'No one matches your search.' : 'There are no members with this status.'}</p>
        </div>
      ) : (
        <ul className={`mt-5 grid gap-3 ${members.loading ? 'opacity-60' : ''}`}>
          {data.items.map((member) => <MemberRow key={member.user_id} member={member} onChanged={members.reload} />)}
        </ul>
      )}
      {data && data.total > data.items.length && (
        <p className="mt-4 text-sm text-[#526d65]">Showing {data.items.length} of {data.total}. Search to find someone specific.</p>
      )}
    </section>
  )
}

function MemberRow({ member, onChanged }: { member: AdminMember; onChanged: () => void }) {
  const [suspending, setSuspending] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const suspended = member.account_status === 'suspended'

  async function reactivate() {
    setBusy(true)
    setError('')
    try {
      await reactivateMember(member.user_id)
      onChanged()
    } catch (cause) {
      setError(errorMessage(cause))
    }
    setBusy(false)
  }

  return (
    <li className={`flex flex-col gap-4 rounded-2xl border bg-white p-5 sm:flex-row sm:items-center ${suspended ? 'border-red-200' : 'border-[#d7e2de]'}`}>
      <Avatar name={member.full_name} photoUrl={null} className="size-12 shrink-0 text-sm text-[#063830]" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          {member.is_admin ? (
            <span className="font-semibold">{member.full_name}</span>
          ) : (
            <Link to={`/profiles/${member.user_id}`} className="font-semibold hover:underline">{member.full_name}</Link>
          )}
          {suspended ? (
            <span className="rounded-full bg-red-700 px-2 py-0.5 text-xs font-semibold text-white">Suspended</span>
          ) : (
            <span className="rounded-full bg-[#e6f6f1] px-2 py-0.5 text-xs font-semibold text-[#12684f]">Active</span>
          )}
          {member.is_admin && <span className="rounded-full bg-[#03332b] px-2 py-0.5 text-xs font-semibold text-white">Admin</span>}
          {member.roles.map((role) => (
            <span key={role} className="rounded-full border border-[#d7e2de] px-2 py-0.5 text-xs text-[#435f57] capitalize">{role === 'worker' ? 'Gig worker' : role}</span>
          ))}
          {member.open_reports > 0 && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900">⚑ {member.open_reports} open report{member.open_reports === 1 ? '' : 's'}</span>
          )}
        </div>
        <p className="mt-1 truncate text-sm text-[#526d65]">{member.email} · {member.phone}</p>
        {suspended && (
          <p className="mt-1 text-sm text-red-800">Suspended {dateTime(member.suspended_at)}: {member.suspension_reason}</p>
        )}
        {error && <p role="alert" className="mt-1 text-sm text-red-700">{error}</p>}
      </div>
      {!member.is_admin && (
        <div className="shrink-0">
          {suspended ? (
            <button type="button" disabled={busy} onClick={() => void reactivate()} className={smallButton}>{busy ? 'Reactivating…' : 'Reactivate'}</button>
          ) : (
            <button type="button" onClick={() => setSuspending(true)} className="inline-flex min-h-10 items-center rounded-xl border border-red-200 bg-white px-4 text-sm font-semibold text-red-700 hover:bg-red-50">
              Suspend
            </button>
          )}
        </div>
      )}
      {suspending && (
        <SuspendDialog
          userId={member.user_id}
          fullName={member.full_name}
          onClose={() => setSuspending(false)}
          onSuspended={() => { setSuspending(false); onChanged() }}
        />
      )}
    </li>
  )
}

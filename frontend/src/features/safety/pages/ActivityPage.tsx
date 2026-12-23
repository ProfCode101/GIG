import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { useAccountSession } from '../../auth'
import { getActivity, getBlockedUsers, unblockUser } from '../api'
import { useLoad } from '../hooks'
import { activityGroups, byDay, groupStyle, taka, timeLabel } from '../service'
import type { ActivityGroup, ActivityItem } from '../types'

const field = 'h-11 rounded-xl border border-[#d7e2de] bg-white px-3 text-sm outline-none focus:border-[#137a59]'
const smallButton = 'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

function isGroup(value: string | null): value is ActivityGroup {
  return activityGroups.some((item) => item.group === value)
}

export function ActivityPage() {
  const { session } = useAccountSession()
  const [params, setParams] = useSearchParams()
  const group = isGroup(params.get('group')) ? (params.get('group') as ActivityGroup) : null
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const offset = Math.max(0, Number(params.get('offset')) || 0)
  const [range, setRange] = useState({ from, to })
  const signedIn = session.status === 'authenticated'
  const activity = useLoad(`${group}|${from}|${to}|${offset}`, (signal) => getActivity({ group, from, to }, offset, signal), signedIn)

  if (session.status === 'signed_out') return <Navigate to="/auth" replace state={{ returnTo: '/activity' }} />

  function update(next: { group?: ActivityGroup | null; from?: string; to?: string; offset?: number }) {
    const merged = { group, from, to, offset: 0, ...next }
    const query = new URLSearchParams()
    if (merged.group) query.set('group', merged.group)
    if (merged.from) query.set('from', merged.from)
    if (merged.to) query.set('to', merged.to)
    if (merged.offset) query.set('offset', String(merged.offset))
    setParams(query)
  }

  function applyRange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    update({ from: range.from, to: range.to })
  }

  const data = activity.data
  const all = data ? Object.values(data.counts).reduce((sum, count) => sum + count, 0) : null
  const tabs: { group: ActivityGroup | null; label: string; count: number | null }[] = [
    { group: null, label: 'All activity', count: all },
    ...activityGroups.map((item) => ({ ...item, count: data?.counts[item.group] ?? null })),
  ]

  return (
    <div className="mx-auto max-w-6xl">
      <div className="border-b border-[#d7e2de] pb-7">
        <p className="text-sm font-semibold text-[#12684f]">Your history on GIG</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">Activity history</h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">
          Everything you did as a client and as a gig worker: tasks, applications, payments, reviews and safety actions.
        </p>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <section aria-labelledby="timeline-title" className="min-w-0">
          <h2 id="timeline-title" className="sr-only">Timeline</h2>
          <div role="tablist" aria-label="Activity type" className="flex flex-wrap gap-2">
            {tabs.map((tab) => {
              const active = tab.group === group
              return (
                <button
                  key={tab.label}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => update({ group: tab.group })}
                  className={`inline-flex min-h-10 items-center gap-2 rounded-full border px-4 text-sm font-semibold ${active ? 'border-[#03332b] bg-[#03332b] text-white' : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'}`}
                >
                  {tab.label}
                  <span className={`rounded-full px-2 text-xs ${active ? 'bg-white/15' : 'bg-[#f2f6f5] text-[#526d65]'}`}>{tab.count ?? '–'}</span>
                </button>
              )
            })}
          </div>

          <form onSubmit={applyRange} className="mt-4 flex flex-wrap items-end gap-3 rounded-2xl border border-[#d7e2de] bg-white p-4">
            <label className="text-xs font-semibold text-[#526d65]">
              From
              <input type="date" value={range.from} max={range.to || undefined} onChange={(event) => setRange({ ...range, from: event.target.value })} className={`${field} mt-1 block`} />
            </label>
            <label className="text-xs font-semibold text-[#526d65]">
              To
              <input type="date" value={range.to} min={range.from || undefined} onChange={(event) => setRange({ ...range, to: event.target.value })} className={`${field} mt-1 block`} />
            </label>
            <button type="submit" className={smallButton}>Show</button>
            {(from || to) && (
              <button type="button" className={smallButton} onClick={() => { setRange({ from: '', to: '' }); update({ from: '', to: '' }) }}>Clear dates</button>
            )}
          </form>

          {activity.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{activity.error}</p>}

          {!data ? (
            <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading your activity…</div>
          ) : data.items.length === 0 ? (
            <div className="mt-5 rounded-2xl border border-dashed border-[#d7e2de] bg-white p-10 text-center">
              <p className="font-semibold">Nothing here yet</p>
              <p className="mt-1 text-sm text-[#526d65]">{from || to || group ? 'No activity matches these filters.' : 'Post a task or apply for one to start your history.'}</p>
            </div>
          ) : (
            <div className={`mt-5 space-y-6 ${activity.loading ? 'opacity-60' : ''}`}>
              {byDay(data.items).map((day) => (
                <section key={day.day} aria-label={day.day}>
                  <h3 className="text-xs font-semibold tracking-wide text-[#526d65] uppercase">{day.day}</h3>
                  <ol className="mt-2 divide-y divide-[#e6eeeb] rounded-2xl border border-[#d7e2de] bg-white">
                    {day.items.map((item, index) => <Row key={`${item.kind}-${item.at}-${index}`} item={item} />)}
                  </ol>
                </section>
              ))}
            </div>
          )}

          {data && data.total > data.limit && (
            <nav aria-label="Pages" className="mt-6 flex items-center justify-between gap-4 text-sm">
              <button type="button" className={smallButton} disabled={offset === 0} onClick={() => update({ offset: Math.max(0, offset - data.limit) })}>Newer</button>
              <span className="text-[#526d65]">{offset + 1}–{Math.min(offset + data.limit, data.total)} of {data.total}</span>
              <button type="button" className={smallButton} disabled={offset + data.limit >= data.total} onClick={() => update({ offset: offset + data.limit })}>Older</button>
            </nav>
          )}
        </section>

        <aside className="space-y-6">
          <BlockedUsers enabled={signedIn} />
          <p className="rounded-2xl bg-[#c5f3e7] p-5 text-sm leading-6 text-[#03332b]">
            <strong className="block">Staying safe</strong>
            Keep payments inside GIG escrow. If someone asks you to pay or talk outside GIG, open their profile, use the ⋮ menu and report them.
          </p>
        </aside>
      </div>
    </div>
  )
}

function Row({ item }: { item: ActivityItem }) {
  const style = groupStyle[item.group]
  const body = (
    <>
      <span aria-hidden="true" className={`grid size-10 shrink-0 place-items-center rounded-full text-base font-semibold ${style.className}`}>{style.icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block font-semibold break-words">{item.title}</span>
        <span className="mt-0.5 block text-xs text-[#526d65]">
          {[style.label, timeLabel(item.at), item.detail].filter(Boolean).join(' · ')}
        </span>
      </span>
      {item.amount_taka !== null && <span className="shrink-0 text-sm font-semibold">{taka(item.amount_taka)}</span>}
      {item.link && <span aria-hidden="true" className="text-lg text-[#526d65]">›</span>}
    </>
  )
  return (
    <li>
      {item.link ? (
        <Link to={item.link} className="flex items-center gap-4 px-4 py-3.5 hover:bg-[#f2f6f5]">{body}</Link>
      ) : (
        <div className="flex items-center gap-4 px-4 py-3.5">{body}</div>
      )}
    </li>
  )
}

function BlockedUsers({ enabled }: { enabled: boolean }) {
  const blocks = useLoad('blocks', (signal) => getBlockedUsers(signal), enabled)
  const [error, setError] = useState('')

  async function unblock(userId: string) {
    setError('')
    try {
      await unblockUser(userId)
      blocks.reload()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }

  const items = blocks.data?.items ?? []
  return (
    <section aria-labelledby="blocked-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5">
      <h2 id="blocked-title" className="font-semibold">Blocked members</h2>
      {blocks.error && <p role="alert" className="mt-2 text-sm text-red-700">{blocks.error}</p>}
      {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      {items.length === 0 ? (
        <p className="mt-2 text-sm text-[#526d65]">{blocks.data ? 'You haven’t blocked anyone.' : 'Loading…'}</p>
      ) : (
        <ul className="mt-3 divide-y divide-[#e6eeeb]">
          {items.map((person) => (
            <li key={person.user_id} className="flex items-center justify-between gap-3 py-2.5">
              <Link to={`/profiles/${person.user_id}`} className="min-w-0 truncate text-sm font-semibold hover:underline">{person.full_name}</Link>
              <button type="button" onClick={() => void unblock(person.user_id)} className="shrink-0 rounded-lg px-2 py-1 text-xs font-semibold text-[#12684f] hover:bg-[#e6f6f1]">
                Unblock
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

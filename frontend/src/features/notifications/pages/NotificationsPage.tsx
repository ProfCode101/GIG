import { Navigate, useSearchParams } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { useAccountSession } from '../../auth'
import { EmailPreferences } from '../components/EmailPreferences'
import { NotificationItem } from '../components/NotificationItem'
import { notificationLink } from '../display'
import { useNotificationFeed } from '../hooks'

export function NotificationsPage() {
  const { session } = useAccountSession()
  const [params, setParams] = useSearchParams()
  const unreadOnly = params.get('filter') === 'unread'
  const signedIn = session.status === 'authenticated'
  const feed = useNotificationFeed({ unreadOnly, enabled: signedIn })

  if (session.status === 'signed_out') return <Navigate to="/auth" replace state={{ returnTo: '/notifications' }} />
  if (!signedIn) return <p role="status" className="text-sm text-[#526d65]">Loading your account…</p>

  const me = { id: session.account.id, roles: session.account.roles }
  const tabs = [
    { label: 'All', unread: false },
    { label: 'Unread', unread: true },
  ]

  return (
    <div className="mx-auto max-w-6xl">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#d7e2de] pb-7">
        <div>
          <p className="text-sm font-semibold text-[#12684f]">Notification center</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">Notifications</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">
            Updates about your tasks, applications, payments and account, newest first.
          </p>
        </div>
        <Button variant="secondary" onClick={feed.markAllRead} disabled={feed.unreadCount === 0}>
          Mark all as read
        </Button>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <section aria-labelledby="feed-title" className="min-w-0">
          <h2 id="feed-title" className="sr-only">Your notifications</h2>
          <div role="tablist" aria-label="Show" className="flex flex-wrap gap-2">
            {tabs.map((tab) => {
              const active = tab.unread === unreadOnly
              return (
                <button
                  key={tab.label}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setParams(tab.unread ? { filter: 'unread' } : {})}
                  className={`inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-full border px-4 text-sm font-semibold ${active ? 'border-[#03332b] bg-[#03332b] text-white' : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'}`}
                >
                  {tab.label}
                  {tab.unread && (
                    <span className={`rounded-full px-2 text-xs ${active ? 'bg-white/15' : 'bg-[#f2f6f5] text-[#526d65]'}`}>{feed.unreadCount}</span>
                  )}
                </button>
              )
            })}
          </div>

          <div className="mt-4 overflow-hidden rounded-2xl border border-[#d7e2de] bg-white">
            {feed.loading && feed.items.length === 0 && <p role="status" className="px-6 py-8 text-sm text-[#526d65]">Loading notifications…</p>}
            {!feed.loading && feed.items.length === 0 && !feed.error && (
              <div className="px-6 py-12 text-center">
                <p className="font-semibold">{unreadOnly ? 'No unread notifications' : 'No notifications yet'}</p>
                <p className="mt-1 text-sm text-[#526d65]">
                  {unreadOnly ? 'You’re all caught up.' : 'When something happens on your tasks or account, it will show up here.'}
                </p>
              </div>
            )}
            <ul className="divide-y divide-[#d7e2de]">
              {feed.items.map((item) => (
                <li key={item.id}>
                  <NotificationItem item={item} to={notificationLink(item, me)} onRead={feed.markRead} />
                </li>
              ))}
            </ul>
          </div>

          {feed.error && (
            <p role="alert" className="mt-3 text-sm text-red-700">
              {feed.error}{' '}
              <button type="button" onClick={feed.reload} className="cursor-pointer font-semibold underline">Try again</button>
            </p>
          )}
          {feed.hasMore && (
            <div className="mt-4 flex justify-center">
              <Button variant="secondary" onClick={feed.loadMore} disabled={feed.loadingMore}>
                {feed.loadingMore ? 'Loading…' : 'Load more'}
              </Button>
            </div>
          )}
        </section>

        <aside>
          <EmailPreferences />
        </aside>
      </div>
    </div>
  )
}

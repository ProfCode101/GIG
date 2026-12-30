import { useEffect, useId, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useAccountSession } from '../../auth'
import { notificationLink } from '../display'
import { useNotificationFeed, useUnreadCount } from '../hooks'
import { NotificationItem } from './NotificationItem'

// The bell icon in the top bar with its dropdown of the latest notifications.

const PREVIEW_SIZE = 6 // how many notifications the dropdown shows

export function NotificationBell() {
  const { session } = useAccountSession()
  const signedIn = session.status === 'authenticated'
  const [open, setOpen] = useState(false)
  const count = useUnreadCount(signedIn) // the red number, refreshed every 30 s
  // The list loads only while the dropdown is open, to avoid needless requests.
  const feed = useNotificationFeed({ limit: PREVIEW_SIZE, enabled: open })
  const wrapper = useRef<HTMLDivElement>(null)
  const panelId = useId()

  // Close on a click outside or on Escape.
  useEffect(() => {
    if (!open) return
    const onClick = (event: MouseEvent) => {
      if (!wrapper.current?.contains(event.target as Node)) setOpen(false)
    }
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  if (!signedIn) return null // no bell for visitors who are not logged in
  const me = { id: session.account.id, roles: session.account.roles }
  const label = count > 0 ? `Notifications, ${count} unread` : 'Notifications'

  return (
    <div ref={wrapper} className="relative">
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="relative grid size-10 cursor-pointer place-items-center rounded-full hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
      >
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="size-5">
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />
        </svg>
        {/* Red badge; capped at 99+ so it stays small. */}
        {count > 0 && (
          <span aria-hidden="true" className="absolute -top-0.5 -right-0.5 grid min-w-5 place-items-center rounded-full bg-[#ef4444] px-1 text-[11px] leading-5 font-bold text-white">
            {count > 99 ? '99+' : count}
          </span>
        )}
      </button>

      {/* The dropdown panel. */}
      {open && (
        <div
          id={panelId}
          role="dialog"
          aria-label="Notifications"
          className="fixed inset-x-4 top-20 z-30 overflow-hidden sm:absolute sm:inset-x-auto sm:top-auto sm:right-0 sm:mt-2 sm:w-96 rounded-2xl border border-[#d7e2de] bg-white text-[#063830] shadow-xl shadow-[#063830]/10"
        >
          <div className="flex items-center justify-between gap-3 border-b border-[#d7e2de] px-4 py-3">
            <p className="font-semibold">
              Notifications
              {feed.unreadCount > 0 && <span className="ml-2 text-sm font-normal text-[#526d65]">{feed.unreadCount} unread</span>}
            </p>
            {feed.unreadCount > 0 && (
              <button type="button" onClick={feed.markAllRead} className="cursor-pointer text-xs font-semibold text-[#12684f] hover:underline">
                Mark all as read
              </button>
            )}
          </div>

          <div className="max-h-[26rem] overflow-y-auto">
            {feed.loading && feed.items.length === 0 && <p role="status" className="px-4 py-6 text-sm text-[#526d65]">Loading notifications…</p>}
            {feed.error && <p role="alert" className="px-4 py-3 text-sm text-red-700">{feed.error}</p>}
            {!feed.loading && !feed.error && feed.items.length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-[#526d65]">You’re all caught up. New updates will appear here.</p>
            )}
            <ul className="divide-y divide-[#d7e2de]">
              {feed.items.map((item) => (
                <li key={item.id}>
                  <NotificationItem item={item} to={notificationLink(item, me)} onRead={feed.markRead} onOpen={() => setOpen(false)} compact />
                </li>
              ))}
            </ul>
          </div>

          <Link
            to="/notifications"
            onClick={() => setOpen(false)}
            className="block border-t border-[#d7e2de] px-4 py-3 text-center text-sm font-semibold text-[#12684f] hover:bg-[#f2f6f5]"
          >
            View all notifications
          </Link>
        </div>
      )}
    </div>
  )
}

import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { getNotifications, markAllNotificationsRead, markNotificationRead } from '../api'
import { timeAgo } from '../format'
import type { AppNotification } from '../types'

type PanelState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; items: AppNotification[] }

type NotificationPanelProps = {
  panelId: string
  onClose: () => void
  onUnreadChange: (count: number) => void
}

/** Where a notification takes me when I click it. */
function destinationFor(item: AppNotification): string | null {
  if (!item.job_id) return null
  return item.category === 'review' ? `/reviews/jobs/${item.job_id}` : `/tasks/${item.job_id}`
}

/** The list that opens under the bell. */
export function NotificationPanel({ panelId, onClose, onUnreadChange }: NotificationPanelProps) {
  const navigate = useNavigate()
  const [state, setState] = useState<PanelState>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    getNotifications(controller.signal)
      .then((result) => {
        setState({ status: 'ready', items: result.items })
        onUnreadChange(result.unread_count)
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setState({ status: 'error', message: errorMessage(error) })
      })
    return () => controller.abort()
  }, [onUnreadChange])

  async function openNotification(item: AppNotification) {
    const destination = destinationFor(item)
    onClose()
    if (destination) navigate(destination)
    if (item.is_read) return
    try {
      const result = await markNotificationRead(item.id)
      onUnreadChange(result.unread_count)
    } catch {
      // The notification stays unread. It can be marked again next time.
    }
  }

  async function markEverythingRead() {
    try {
      const result = await markAllNotificationsRead()
      setState((current) =>
        current.status === 'ready'
          ? { status: 'ready', items: current.items.map((item) => ({ ...item, is_read: true })) }
          : current,
      )
      onUnreadChange(result.unread_count)
    } catch (error) {
      setState({ status: 'error', message: errorMessage(error) })
    }
  }

  const hasUnread = state.status === 'ready' && state.items.some((item) => !item.is_read)

  return (
    <div
      id={panelId}
      className="absolute right-0 z-20 mt-2 w-80 max-w-[calc(100vw-2.5rem)] rounded-xl border border-[#d7e2de] bg-white text-sm text-[#063830] shadow-md"
    >
      <div className="flex items-center justify-between gap-3 border-b border-[#e6eeeb] px-4 py-3">
        <h2 className="font-semibold">Notifications</h2>
        {hasUnread && (
          <button type="button" onClick={markEverythingRead} className="cursor-pointer text-xs font-semibold underline underline-offset-4">
            Mark all as read
          </button>
        )}
      </div>

      {state.status === 'loading' && (
        <p role="status" className="px-4 py-6 text-[#526d65]">Loading…</p>
      )}
      {state.status === 'error' && (
        <p role="alert" className="px-4 py-6 text-[#7a2218]">{state.message}</p>
      )}
      {state.status === 'ready' && state.items.length === 0 && (
        <p className="px-4 py-6 text-[#526d65]">You’re all caught up. New updates will show up here.</p>
      )}
      {state.status === 'ready' && state.items.length > 0 && (
        <ul className="max-h-96 overflow-y-auto">
          {state.items.map((item) => (
            <li key={item.id} className="border-b border-[#e6eeeb] last:border-b-0">
              <button
                type="button"
                onClick={() => openNotification(item)}
                className="flex w-full cursor-pointer gap-3 px-4 py-3 text-left hover:bg-[#f3f7f6] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[#12684f]"
              >
                <span
                  aria-hidden="true"
                  className={`mt-1.5 size-2 shrink-0 rounded-full ${item.is_read ? 'bg-transparent' : 'bg-[#2bad80]'}`}
                />
                <span className="min-w-0">
                  <span className={`block ${item.is_read ? '' : 'font-semibold'}`}>
                    {item.is_read ? '' : <span className="sr-only">Unread: </span>}
                    {item.title}
                  </span>
                  <span className="mt-0.5 line-clamp-2 block text-[#526d65]">{item.message}</span>
                  <span className="mt-1 block text-xs text-[#526d65]">{timeAgo(item.created_at)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

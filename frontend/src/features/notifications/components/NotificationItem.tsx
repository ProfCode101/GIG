import { useNavigate } from 'react-router'
import { categoryLabel, categoryStyle, timeAgo } from '../display'
import type { AppNotification } from '../types'

// One row in a notification list. Used in two places:
//   the bell dropdown (compact: small, no badge, no buttons) and /notifications (full, with Pin and Mark read).
// It does not call the server itself; the parent passes onRead/onPin from useNotificationFeed.

type NotificationItemProps = {
  item: AppNotification
  /** Where the notification leads, or null when there is nothing to open. */
  to: string | null
  onRead: (id: string) => void
  /** Called after the user picks the notification, e.g. to close the bell menu. */
  onOpen?: () => void
  compact?: boolean
  /** Pin/unpin. Optional: when it is missing (the bell), no Pin button is drawn. */
  onPin?: (id: string) => void
}

export function NotificationItem({ item, to, onRead, onOpen, compact = false, onPin }: NotificationItemProps) {
  const navigate = useNavigate()

  // Clicking the text: mark it read, close the bell menu if any, and go to the related page.
  function open() {
    if (!item.is_read) onRead(item.id)
    onOpen?.()
    if (to) navigate(to)
  }

  return (
    // Unread rows get a light green background and a green dot.
    <div className={`flex gap-3 ${compact ? 'px-4 py-3' : 'px-5 py-4 sm:px-6'} ${item.is_read ? '' : 'bg-[#f2fbf8]'}`}>
      <span
        aria-hidden="true"
        className={`mt-1.5 size-2.5 shrink-0 rounded-full ${item.is_read ? 'bg-transparent' : 'bg-[#2bad80]'}`}
      />
      <button
        type="button"
        onClick={open}
        className="min-w-0 flex-1 cursor-pointer text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]"
      >
        <span className="flex flex-wrap items-center gap-2">
          <span className={`text-sm ${item.is_read ? 'font-medium' : 'font-semibold'}`}>{item.title}</span>
          {!compact && (
            <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${categoryStyle[item.category]}`}>
              {categoryLabel[item.category]}
            </span>
          )}
          {!item.is_read && <span className="sr-only">(unread)</span>}
        </span>
        <span className="mt-0.5 block text-sm leading-relaxed text-[#526d65]">{item.message}</span>
        <time dateTime={item.created_at} title={new Date(item.created_at).toLocaleString()} className="mt-1 block text-xs text-[#526d65]">
          {timeAgo(item.created_at)}
        </time>
      </button>
      {/* Pin button: full list only. aria-pressed tells screen readers whether it is pinned. */}
        {!compact && onPin && (
        <button
          type="button"
          onClick={() => onPin(item.id)}
          aria-pressed={item.is_pinned}
          className="h-fit shrink-0 cursor-pointer rounded-lg px-2 py-1 text-xs font-semibold text-[#12684f] hover:bg-[#e6f6f1]"
        >
          {item.is_pinned ? '📌 Unpin' : 'Pin'}
        </button>
      )}
      {/* "Mark read" button: only for unread rows in the full list. */}
      {!compact && !item.is_read && (
        <button
          type="button"
          onClick={() => onRead(item.id)}
          className="h-fit shrink-0 cursor-pointer rounded-lg px-2 py-1 text-xs font-semibold text-[#12684f] hover:bg-[#e6f6f1]"
        >
          Mark read
        </button>
      )}
    </div>
  )
}

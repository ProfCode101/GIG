import { useEffect, useRef, useState } from 'react'
import { useUnreadCount } from '../hooks'
import { NotificationPanel } from './NotificationPanel'

const panelId = 'notification-panel'

/** The bell in the header. It shows the unread number and opens the list. */
export function NotificationBell() {
  const { count, setCount } = useUnreadCount()
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)

  // Close the list when I click somewhere else or press Escape.
  useEffect(() => {
    if (!open) return

    function closeOnOutsideClick(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false)
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') setOpen(false)
    }

    document.addEventListener('mousedown', closeOnOutsideClick)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('mousedown', closeOnOutsideClick)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [open])

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-label={count > 0 ? `Notifications, ${count} unread` : 'Notifications'}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((current) => !current)}
        className="relative grid size-10 cursor-pointer place-items-center rounded-full hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
      >
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="size-5">
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />
        </svg>
        {count > 0 && (
          <span
            aria-hidden="true"
            className="absolute top-0 right-0 grid min-w-4.5 place-items-center rounded-full bg-[#2bad80] px-1 text-[11px] leading-4.5 font-bold text-[#032f26]"
          >
            {count > 9 ? '9+' : count}
          </span>
        )}
      </button>
      {open && <NotificationPanel panelId={panelId} onClose={() => setOpen(false)} onUnreadChange={setCount} />}
    </div>
  )
}

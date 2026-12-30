// Display helpers: labels, colours, where a click leads, and "5 minutes ago" text. No server calls.
import type { UserRole } from '../auth/types'
import type { AppNotification, NotificationCategory } from './types'

/** The badge text for each category. */
export const categoryLabel: Record<NotificationCategory, string> = {
  job: 'Task',
  money: 'Payment',
  account: 'Account',
  safety: 'Safety',
  chat: 'Message',
  review: 'Review',
}

/** The badge colours (Tailwind classes) for each category. */
export const categoryStyle: Record<NotificationCategory, string> = {
  job: 'bg-[#e6f6f1] text-[#12684f]',
  money: 'bg-[#baf3e9] text-[#063830]',
  account: 'bg-[#eef1f8] text-[#2f4a7a]',
  safety: 'bg-[#fdecec] text-[#9b2c2c]',
  chat: 'bg-[#f3eefb] text-[#5b3a8c]',
  review: 'bg-[#fff6e0] text-[#7a5a00]',
}

// Notification types about a hired task's money or progress: they all open the escrow page.
const escrowTypes = new Set([
  'job_funded',
  'hired',
  'start_reminder',
  'marked_in_progress',
  'delivery_submitted',
  'revision_requested',
  'auto_release_warning',
  'payment_released',
  'refund_sent',
  'payout_sent',
  'payout_failed',
  'job_cancelled',
  'worker_no_show_refund',
  'dispute_opened',
  'dispute_decision',
  'new_message',
])

/** Where clicking a notification takes the user, or null if there is nothing to open. */
export function notificationLink(item: AppNotification, me: { id: string; roles: UserRole[] }): string | null {
  const job = item.job_id ? encodeURIComponent(item.job_id) : null
  // Types with their own page first; anything else about a task falls through to escrow below.
  switch (item.type) {
    case 'proposal_received':
      return job ? `/client/jobs/${job}/applicants` : '/client/jobs'
    case 'hire_window_ending':
    case 'job_expired_refund':
      return '/client/jobs'
    case 'proposal_rejected':
      return '/offers'
    case 'verification_result':
      return '/verification/approval'
    case 'report_received':
      return '/activity'
    case 'password_changed':
    case 'account_locked':
      return '/profile'
    case 'review_received':
    case 'review_reminder':
      return job ? `/reviews/${job}` : `/profiles/${encodeURIComponent(me.id)}`
  }
  if (escrowTypes.has(item.type) && job) return `/payments/jobs/${job}/escrow`
  return null
}

const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })
const steps: [Intl.RelativeTimeFormatUnit, number][] = [
  ['year', 31_536_000],
  ['month', 2_592_000],
  ['week', 604_800],
  ['day', 86_400],
  ['hour', 3_600],
  ['minute', 60],
]

/** "just now", "5 minutes ago", "yesterday"… */
export function timeAgo(iso: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000)
  for (const [unit, size] of steps) {
    if (Math.abs(seconds) >= size) return relative.format(Math.round(seconds / size), unit)
  }
  return 'just now'
}

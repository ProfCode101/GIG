// TypeScript copies of the backend's JSON shapes (backend/app/modules/notifications/schemas.py).
// If the backend adds a field, add it here too, or TypeScript will not let components use it.

// The six groups a notification belongs to; each gets its own coloured badge (display.ts).
export type NotificationCategory = 'job' | 'money' | 'account' | 'safety' | 'chat' | 'review'

/** One notification (NotificationOut in the backend). */
export type AppNotification = {
  id: string
  /** The notification type code, e.g. "proposal_received". */
  type: string
  category: NotificationCategory
  title: string
  message: string
  job_id: string | null
  is_read: boolean
  created_at: string
  /** Pinned ones are listed first by the backend; at most 3. */
  is_pinned: boolean
}

/** GET /notifications: one page plus the totals. */
export type NotificationPage = {
  items: AppNotification[]
  total: number
  unread_count: number
  limit: number
  offset: number
}

/** The bell number, returned by the poll and by every "mark read". */
export type UnreadCount = { unread_count: number }
/** PATCH /notifications/{id}/pin: the new state and how many are pinned now. */
export type PinResult = { is_pinned: boolean; pin_count: number }

/** One row of the "Email me about" panel. */
export type NotificationPreference = {
  type: string
  category: NotificationCategory
  title: string
  /** Mandatory types are always emailed and cannot be turned off. */
  mandatory: boolean
  email_enabled: boolean
}

export type PreferenceList = { items: NotificationPreference[] }

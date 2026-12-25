export type NotificationCategory = 'job' | 'money' | 'account' | 'safety' | 'chat' | 'review'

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
}

export type NotificationPage = {
  items: AppNotification[]
  total: number
  unread_count: number
  limit: number
  offset: number
}

export type UnreadCount = { unread_count: number }

export type NotificationPreference = {
  type: string
  category: NotificationCategory
  title: string
  /** Mandatory types are always emailed and cannot be turned off. */
  mandatory: boolean
  email_enabled: boolean
}

export type PreferenceList = { items: NotificationPreference[] }

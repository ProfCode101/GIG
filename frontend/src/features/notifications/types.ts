// These types mirror backend/app/modules/notifications/schemas.py

export type AppNotification = {
  id: string
  type: string
  category: string
  title: string
  message: string
  job_id: string | null
  is_read: boolean
  created_at: string
}

export type NotificationList = {
  items: AppNotification[]
  total: number
  unread_count: number
  limit: number
  offset: number
}

export type UnreadCount = {
  unread_count: number
}

import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { NotificationList, UnreadCount } from './types'

export const getNotifications = (signal?: AbortSignal, limit = 20) =>
  apiGet<NotificationList>(`/notifications?limit=${limit}`, signal)

/** The number shown on the bell. */
export const getUnreadCount = (signal?: AbortSignal) =>
  apiGet<UnreadCount>('/notifications/unread-count', signal)

export const markNotificationRead = (id: string) => apiPost<UnreadCount>(`/notifications/${id}/read`)

export const markAllNotificationsRead = () => apiPost<UnreadCount>('/notifications/read-all')

import { apiGet, apiPost, apiPut } from '../../shared/api/apiClient'
import type { NotificationPage, PreferenceList, UnreadCount } from './types'

export const PAGE_SIZE = 20

export function getNotifications(
  { unreadOnly = false, offset = 0, limit = PAGE_SIZE }: { unreadOnly?: boolean; offset?: number; limit?: number },
  signal?: AbortSignal,
): Promise<NotificationPage> {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (unreadOnly) params.set('unread_only', 'true')
  return apiGet(`/notifications?${params.toString()}`, signal)
}

export function getUnreadCount(signal?: AbortSignal): Promise<UnreadCount> {
  return apiGet('/notifications/unread-count', signal)
}

export function markNotificationRead(id: string): Promise<UnreadCount> {
  return apiPost(`/notifications/${encodeURIComponent(id)}/read`)
}

export function markAllNotificationsRead(): Promise<UnreadCount> {
  return apiPost('/notifications/read-all')
}

export function getPreferences(signal?: AbortSignal): Promise<PreferenceList> {
  return apiGet('/notifications/preferences', signal)
}

export function updatePreference(type: string, emailEnabled: boolean): Promise<PreferenceList> {
  return apiPut('/notifications/preferences', { items: [{ type, email_enabled: emailEnabled }] })
}

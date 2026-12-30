// One small function per backend endpoint. Nothing else in the feature builds URLs.
// apiGet/apiPost/... (shared apiClient) add the login token, prefix the API address,
// turn JSON into objects and throw an error with the backend's "detail" message on failure.
import { apiGet, apiPost, apiPut, apiPatch } from '../../shared/api/apiClient'
import type { NotificationPage, PreferenceList, UnreadCount, PinResult } from './types'

export const PAGE_SIZE = 20 // notifications per page on /notifications

/** GET /notifications?limit=&offset=[&unread_only=true]. signal lets React cancel an old request. */
export function getNotifications(
  { unreadOnly = false, offset = 0, limit = PAGE_SIZE }: { unreadOnly?: boolean; offset?: number; limit?: number },
  signal?: AbortSignal,
): Promise<NotificationPage> {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (unreadOnly) params.set('unread_only', 'true')
  return apiGet(`/notifications?${params.toString()}`, signal)
}

/** GET /notifications/unread-count: the bell's number. */
export function getUnreadCount(signal?: AbortSignal): Promise<UnreadCount> {
  return apiGet('/notifications/unread-count', signal)
}

/** POST /notifications/{id}/read. encodeURIComponent keeps odd characters from breaking the URL. */
export function markNotificationRead(id: string): Promise<UnreadCount> {
  return apiPost(`/notifications/${encodeURIComponent(id)}/read`)
}

/** POST /notifications/read-all */
export function markAllNotificationsRead(): Promise<UnreadCount> {
  return apiPost('/notifications/read-all')
}

/** GET /notifications/preferences */
export function getPreferences(signal?: AbortSignal): Promise<PreferenceList> {
  return apiGet('/notifications/preferences', signal)
}

/** PUT /notifications/preferences, one switch at a time. */
export function updatePreference(type: string, emailEnabled: boolean): Promise<PreferenceList> {
  return apiPut('/notifications/preferences', { items: [{ type, email_enabled: emailEnabled }] })
}

/** PATCH /notifications/{id}/pin: pins if unpinned, unpins if pinned. Fails with 409 at 3 pins. */
export function togglePin(id: string): Promise<PinResult> {
  return apiPatch(`/notifications/${encodeURIComponent(id)}/pin`, {})
}
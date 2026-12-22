import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { MyAccess, QueueItem, QueueResponse, RejectBody, RequestDetail, VerificationStatus } from './types'

export function getMyAccess(signal?: AbortSignal): Promise<MyAccess> {
  return apiGet('/admin/me', signal)
}

export function listVerificationQueue(
  query: { status: VerificationStatus; q?: string; offset?: number; limit?: number },
  signal?: AbortSignal,
): Promise<QueueResponse> {
  const params = new URLSearchParams({ status: query.status })
  if (query.q?.trim()) params.set('q', query.q.trim())
  if (query.offset) params.set('offset', String(query.offset))
  if (query.limit) params.set('limit', String(query.limit))
  return apiGet(`/admin/verifications?${params.toString()}`, signal)
}

export function getVerificationRequest(userId: string, signal?: AbortSignal): Promise<RequestDetail> {
  return apiGet(`/admin/verifications/${encodeURIComponent(userId)}`, signal)
}

export function approveVerification(userId: string): Promise<QueueItem> {
  return apiPost(`/admin/verifications/${encodeURIComponent(userId)}/approve`)
}

export function rejectVerification(userId: string, body: RejectBody): Promise<QueueItem> {
  return apiPost(`/admin/verifications/${encodeURIComponent(userId)}/reject`, body)
}

export function registerAdmin(body: {
  full_name: string
  email: string
  password: string
  admin_code: string
}): Promise<{ email: string }> {
  return apiPost('/admin/register', body)
}

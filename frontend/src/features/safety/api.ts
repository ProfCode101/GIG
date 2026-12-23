import { apiGet, apiPost } from '../../shared/api/apiClient'
import type {
  AccountStatus,
  ActivityPage,
  ActivityQuery,
  AdminMember,
  AdminMemberList,
  AdminReport,
  AdminReportList,
  BlockedUser,
  Relationship,
  ReportBody,
  ReportStatus,
} from './types'

const id = encodeURIComponent

export function getActivity(query: ActivityQuery, offset: number, signal?: AbortSignal): Promise<ActivityPage> {
  const params = new URLSearchParams({ limit: '30', offset: String(offset) })
  if (query.group) params.set('group', query.group)
  if (query.from) params.set('from', query.from)
  if (query.to) params.set('to', query.to)
  return apiGet(`/activity?${params.toString()}`, signal)
}

export function getRelationship(userId: string, signal?: AbortSignal): Promise<Relationship> {
  return apiGet(`/safety/users/${id(userId)}`, signal)
}

export function getBlockedUsers(signal?: AbortSignal): Promise<{ items: BlockedUser[] }> {
  return apiGet('/safety/blocks', signal)
}

export function blockUser(userId: string): Promise<Relationship> {
  return apiPost(`/safety/blocks/${id(userId)}`)
}

export function unblockUser(userId: string): Promise<Relationship> {
  return apiPost(`/safety/blocks/${id(userId)}/remove`)
}

export function reportUser(body: ReportBody): Promise<{ id: string; status: ReportStatus }> {
  return apiPost('/safety/reports', body)
}

// ---------- admins ----------

export function listReports(status: ReportStatus, signal?: AbortSignal): Promise<AdminReportList> {
  return apiGet(`/admin/reports?status=${status}&limit=50`, signal)
}

export function decideReport(reportId: string, decision: 'resolved' | 'dismissed', note: string): Promise<AdminReport> {
  return apiPost(`/admin/reports/${id(reportId)}/decision`, { decision, note })
}

export function listMembers(status: AccountStatus | null, q: string, signal?: AbortSignal): Promise<AdminMemberList> {
  const params = new URLSearchParams({ limit: '50' })
  if (status) params.set('status', status)
  if (q.trim()) params.set('q', q.trim())
  return apiGet(`/admin/users?${params.toString()}`, signal)
}

export function suspendMember(userId: string, reason: string, reportId?: string): Promise<AdminMember> {
  return apiPost(`/admin/users/${id(userId)}/suspend`, { reason, report_id: reportId ?? null })
}

export function reactivateMember(userId: string): Promise<AdminMember> {
  return apiPost(`/admin/users/${id(userId)}/reactivate`)
}

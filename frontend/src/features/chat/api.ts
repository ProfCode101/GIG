import { apiGet, apiPost } from '../../shared/api/apiClient'
export type ChatMessage = { id: string; seq: number; sender_id: string | null; body: string; created_at: string }
export type ChatHistory = { user_id: string; writable: boolean; messages: ChatMessage[]; hidden_ids?: string[] }
export const history = (id: string, before?: number) => apiGet<ChatHistory>(`/chat/jobs/${id}${before ? `?before=${before}` : ''}`)
export const ticket = (id: string) => apiPost<{ ticket: string }>(`/chat/jobs/${id}/ticket`)
export function socketUrl(id: string) {
  const base = new URL(import.meta.env.VITE_API_URL || '/api', window.location.origin)
  base.pathname = `${base.pathname.replace(/\/$/, '')}/chat/jobs/${id}/ws`
  base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:'
  return base.toString()
}

export type ChatReportReason = 'harassment' | 'scam' | 'fake_profile' | 'inappropriate_content' | 'other'
export type ChatReport = { reason: ChatReportReason; details: string; message_id?: string | null }
/** Report the other person in this job chat (optionally one of their messages) to the GIG admins. */
export const reportChat = (jobId: string, report: ChatReport) =>
  apiPost<{ id: string; status: string; created_at: string }>(`/chat/jobs/${jobId}/report`, report)

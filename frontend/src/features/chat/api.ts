// Backend calls and types for the job chat (backend/app/modules/chat/api.py).
import { apiGet, apiPost } from '../../shared/api/apiClient'

/** One message. seq is its order number; sender_id is null for system messages. */
export type ChatMessage = { id: string; seq: number; sender_id: string | null; body: string; created_at: string }
/** GET history reply. user_id = me; writable = can I send now; hidden_ids = messages hidden by an admin. */
export type ChatHistory = { user_id: string; writable: boolean; messages: ChatMessage[]; hidden_ids?: string[] }
/** GET /chat/jobs/{id}: the newest 100 messages, or the 100 before seq "before" (Load older). */
export const history = (id: string, before?: number) => apiGet<ChatHistory>(`/chat/jobs/${id}${before ? `?before=${before}` : ''}`)
/** POST /chat/jobs/{id}/ticket: a one-time pass (60 s) for opening the WebSocket. */
export const ticket = (id: string) => apiPost<{ ticket: string }>(`/chat/jobs/${id}/ticket`)
/** The WebSocket address: same server as the API, with ws:// (or wss:// on https). */
export function socketUrl(id: string) {
  const base = new URL(import.meta.env.VITE_API_URL || '/api', window.location.origin)
  base.pathname = `${base.pathname.replace(/\/$/, '')}/chat/jobs/${id}/ws`
  base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:'
  return base.toString()
}

// Reporting (the "⚑ Report" buttons)
export type ChatReportReason = 'harassment' | 'scam' | 'fake_profile' | 'inappropriate_content' | 'other'
export type ChatReport = { reason: ChatReportReason; details: string; message_id?: string | null }
/** Report the other person in this job chat (optionally one of their messages) to the GIG admins. */
export const reportChat = (jobId: string, report: ChatReport) =>
  apiPost<{ id: string; status: string; created_at: string }>(`/chat/jobs/${jobId}/report`, report)

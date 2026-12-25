import { useState } from 'react'
import { errorMessage } from '../../../shared/api/apiClient'
import { getReportTranscript, hideReportMessage } from '../api'
import { dateTime } from '../service'
import type { AdminReport, ChatTranscript } from '../types'

const smallButton =
  'inline-flex min-h-9 cursor-pointer items-center justify-center rounded-lg border border-[#d7e2de] bg-white px-3 text-xs font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

/** For a report made from a job chat: the reported message, the full conversation, and hiding messages. */
export function ChatEvidence({ report, onChanged }: { report: AdminReport; onChanged: () => void }) {
  const [transcript, setTranscript] = useState<ChatTranscript | null>(null)
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState('')

  async function toggle() {
    if (open) return setOpen(false)
    setOpen(true)
    if (transcript) return
    setBusy('load')
    setError('')
    try {
      setTranscript(await getReportTranscript(report.id))
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setBusy(null)
    }
  }

  async function hide(messageId: string) {
    const reason = window.prompt('Why are you hiding this message? (shown only to admins)', 'Breaks GIG’s chat rules')
    if (!reason || reason.trim().length < 3) return
    setBusy(messageId)
    setError('')
    try {
      setTranscript(await hideReportMessage(report.id, messageId, reason.trim()))
      onChanged()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="mt-3 rounded-xl border border-[#d7e2de] p-4">
      <p className="text-xs font-semibold tracking-wide text-[#526d65] uppercase">💬 Reported from the job chat</p>
      {report.message ? (
        <div className="mt-2">
          <p className="text-xs text-[#526d65]">Reported message · sent {dateTime(report.message.sent_at)}</p>
          <blockquote className="mt-1 rounded-lg border-l-4 border-red-300 bg-red-50 p-3 text-sm whitespace-pre-wrap break-words">
            {report.message.body}
          </blockquote>
          {report.message.hidden && <p className="mt-1 text-xs font-semibold text-red-700">Hidden from both members</p>}
        </div>
      ) : (
        <p className="mt-2 text-sm text-[#526d65]">The whole conversation was reported.</p>
      )}

      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" onClick={() => void toggle()} aria-expanded={open} className={smallButton}>
          {open ? 'Hide conversation' : 'Read the conversation'}
        </button>
        {report.message && !report.message.hidden && (
          <button type="button" disabled={busy !== null} onClick={() => void hide(report.message!.id)} className={`${smallButton} text-red-700`}>
            Hide this message
          </button>
        )}
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}

      {open && (
        <div className="mt-3">
          {busy === 'load' && <p role="status" className="text-sm text-[#526d65]">Loading conversation…</p>}
          {transcript && transcript.messages.length === 0 && <p className="text-sm text-[#526d65]">No messages in this conversation.</p>}
          {transcript && transcript.messages.length > 0 && (
            <ol aria-label="Conversation" className="max-h-96 space-y-2 overflow-y-auto rounded-lg bg-[#f7faf9] p-3">
              {transcript.messages.map((m) => {
                const flagged = m.id === transcript.reported_message_id
                return (
                  <li key={m.id} className={`rounded-lg border p-3 text-sm ${flagged ? 'border-red-300 bg-red-50' : 'border-[#d7e2de] bg-white'}`}>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className={`text-xs font-semibold ${m.is_reported_member ? 'text-red-800' : 'text-[#526d65]'}`}>
                        {m.sender_name}{flagged && ' · reported message'}
                      </span>
                      <time className="text-xs text-[#526d65]">{dateTime(m.created_at)}</time>
                    </div>
                    <p className={`mt-1 whitespace-pre-wrap break-words ${m.hidden ? 'text-[#526d65] line-through' : ''}`}>{m.body}</p>
                    {m.hidden ? (
                      <p className="mt-1 text-xs font-semibold text-red-700">Hidden from members{m.hidden_reason ? `: ${m.hidden_reason}` : ''}</p>
                    ) : m.sender_name !== 'System' && (
                      <button type="button" disabled={busy !== null} onClick={() => void hide(m.id)} className="mt-1 cursor-pointer text-xs font-semibold text-red-700 hover:underline disabled:opacity-50">
                        {busy === m.id ? 'Hiding…' : 'Hide message'}
                      </button>
                    )}
                  </li>
                )
              })}
            </ol>
          )}
        </div>
      )}
    </div>
  )
}

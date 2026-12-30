import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage } from '../../../shared/api/apiClient'
import { reportChat, type ChatMessage, type ChatReportReason } from '../api'

// The pop-up form for reporting the other person in a chat (one message or the whole conversation).
// It sends POST /chat/jobs/{id}/report; the report then waits in the admins' queue.

// The choices in the form. code must match ReportReason in the backend (chat/reports.py).
const reasons: { code: ChatReportReason; label: string; help: string }[] = [
  { code: 'harassment', label: 'Harassment or abuse', help: 'Rude, threatening or abusive messages.' },
  { code: 'scam', label: 'Scam or payment outside GIG', help: 'Asked to pay or be paid outside escrow, or tried to cheat.' },
  { code: 'inappropriate_content', label: 'Inappropriate content', help: 'Offensive, sexual or hateful messages.' },
  { code: 'fake_profile', label: 'Pretending to be someone else', help: 'Not the person on their profile.' },
  { code: 'other', label: 'Something else', help: 'Tell us what happened below.' },
]

type ReportChatDialogProps = {
  jobId: string
  /** The message being reported, or null to report the whole conversation. */
  message: ChatMessage | null
  onClose: () => void
  onReported: () => void
}

export function ReportChatDialog({ jobId, message, onClose, onReported }: ReportChatDialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const [reason, setReason] = useState<ChatReportReason | ''>('')
  const [details, setDetails] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // Open the browser's built-in modal dialog when this component appears, close it when it goes.
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    // Check here first for instant feedback; the backend checks the same rules again.
    if (!reason) return setError('Choose what the problem is.')
    if (details.trim().length < 10) return setError('Please describe what happened in at least 10 characters.')
    setBusy(true)
    setError('')
    try {
      await reportChat(jobId, { reason, details: details.trim(), message_id: message?.id ?? null })
      onReported()
    } catch (cause) {
      setError(errorMessage(cause))
      setBusy(false)
    }
  }

  return (
    <dialog
      ref={ref}
      aria-labelledby="report-chat-title"
      onCancel={(event) => { event.preventDefault(); onClose() }}
      onClick={(event) => { if (event.target === ref.current) onClose() }}
      className="m-auto w-[min(32rem,calc(100%-2rem))] rounded-2xl p-0 text-[#03332b] backdrop:bg-[#03332b]/50"
    >
      <form onSubmit={(event) => void submit(event)} className="space-y-5 p-6">
        <div>
          <h2 id="report-chat-title" className="text-xl font-semibold">{message ? 'Report this message' : 'Report this conversation'}</h2>
          <p className="mt-2 text-sm text-[#526d65]">
            A GIG admin will read this conversation and can hide messages or suspend the account. The other person isn’t told who reported them.
          </p>
        </div>

        {message && (
          <blockquote className="rounded-xl border-l-4 border-red-300 bg-red-50 p-3 text-sm whitespace-pre-wrap break-words text-[#203c35]">
            {message.body}
          </blockquote>
        )}

        <fieldset>
          <legend className="text-sm font-semibold">What’s the problem?</legend>
          <div className="mt-2 space-y-2">
            {reasons.map((item) => (
              <label key={item.code} className={`flex cursor-pointer gap-3 rounded-xl border p-3 text-sm ${reason === item.code ? 'border-[#03332b] bg-[#f2f6f5]' : 'border-[#d7e2de]'}`}>
                <input type="radio" name="chat-report-reason" value={item.code} checked={reason === item.code} onChange={() => { setReason(item.code); setError('') }} className="mt-1 accent-[#03332b]" />
                <span>
                  <span className="block font-semibold">{item.label}</span>
                  <span className="text-[#526d65]">{item.help}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <label className="block text-sm font-semibold">
          What happened?
          <textarea
            value={details}
            onChange={(event) => { setDetails(event.target.value); setError('') }}
            maxLength={2000}
            rows={3}
            placeholder="Give the admin a little context."
            className="mt-2 w-full rounded-xl border border-[#d7e2de] p-3 text-sm font-normal outline-none focus:border-[#137a59]"
          />
        </label>

        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        <div className="flex justify-end gap-3">
          <button type="button" onClick={onClose} className="inline-flex min-h-11 items-center rounded-xl border border-[#d7e2de] bg-white px-5 text-sm font-semibold hover:bg-[#f2f6f5]">Cancel</button>
          <button type="submit" disabled={busy} className="inline-flex min-h-11 items-center rounded-xl bg-red-700 px-5 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60">
            {busy ? 'Sending…' : 'Send report'}
          </button>
        </div>
      </form>
    </dialog>
  )
}

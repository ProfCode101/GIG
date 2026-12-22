import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../../shared/components/Button'
import { rejectionReasons } from '../service'
import type { RejectBody, RejectionReason } from '../types'

type Props = {
  busy: boolean
  onCancel: () => void
  onReject: (body: RejectBody) => void
}

export function RejectForm({ busy, onCancel, onReject }: Props) {
  const [reason, setReason] = useState<RejectionReason | ''>('')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!reason) return setError('Choose a reason. The user will see it.')
    if (reason === 'other' && !note.trim()) return setError('Explain the reason when choosing “Other”.')
    setError('')
    onReject({ reason_code: reason, note: note.trim() || undefined })
  }

  return (
    <form onSubmit={handleSubmit} className="mt-5 rounded-2xl border border-red-200 bg-red-50/60 p-5" noValidate>
      <fieldset>
        <legend className="text-sm font-semibold">Why are you rejecting this request?</legend>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {rejectionReasons.map((item) => (
            <label
              key={item.code}
              className={`flex cursor-pointer gap-3 rounded-xl border bg-white p-3 text-sm ${reason === item.code ? 'border-red-400 ring-1 ring-red-300' : 'border-[#d7e2de]'}`}
            >
              <input
                type="radio"
                name="reason"
                value={item.code}
                checked={reason === item.code}
                onChange={() => setReason(item.code)}
                className="mt-0.5 accent-red-700"
              />
              <span>
                <span className="block font-semibold">{item.label}</span>
                <span className="mt-0.5 block text-xs text-[#526d65]">{item.help}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <label className="mt-4 block text-sm font-semibold" htmlFor="reject-note">
        Note to the user {reason === 'other' ? '(required)' : '(optional)'}
      </label>
      <textarea
        id="reject-note"
        value={note}
        onChange={(event) => setNote(event.target.value)}
        maxLength={500}
        rows={3}
        placeholder="e.g. Please upload a sharper photo with all four corners visible."
        className="mt-2 w-full rounded-xl border border-[#d7e2de] bg-white p-3 text-sm outline-none focus:border-[#137a59]"
      />
      {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={busy}
          className="inline-flex min-h-12 items-center justify-center rounded-xl bg-red-700 px-5 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60"
        >
          {busy ? 'Rejecting…' : 'Reject request'}
        </button>
        <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
      </div>
    </form>
  )
}

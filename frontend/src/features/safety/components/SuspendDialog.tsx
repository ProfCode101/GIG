import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage } from '../../../shared/api/apiClient'
import { suspendMember } from '../api'
import type { AdminMember } from '../types'

type Props = {
  userId: string
  fullName: string
  reportId?: string
  suggestedReason?: string
  onClose: () => void
  onSuspended: (member: AdminMember) => void
}

/** Admin: suspend a member with a reason they will see when they try to log in. */
export function SuspendDialog({ userId, fullName, reportId, suggestedReason = '', onClose, onSuspended }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const [reason, setReason] = useState(suggestedReason)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (reason.trim().length < 5) return setError('Write a reason of at least 5 characters. The member will see it.')
    setBusy(true)
    setError('')
    try {
      onSuspended(await suspendMember(userId, reason.trim(), reportId))
    } catch (cause) {
      setError(errorMessage(cause))
      setBusy(false)
    }
  }

  return (
    <dialog
      ref={ref}
      aria-labelledby="suspend-title"
      onCancel={(event) => { event.preventDefault(); onClose() }}
      onClick={(event) => { if (event.target === ref.current) onClose() }}
      className="m-auto w-[min(32rem,calc(100%-2rem))] rounded-2xl p-0 text-[#03332b] backdrop:bg-[#03332b]/50"
    >
      <form onSubmit={(event) => void submit(event)} className="p-6">
        <h2 id="suspend-title" className="text-xl font-semibold">Suspend {fullName}?</h2>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm leading-6 text-[#203c35]">
          <li>They are logged out at once and can’t log in until you reactivate them.</li>
          <li>They see your reason when they try to log in.</li>
          {reportId && <li>This report is marked as resolved.</li>}
        </ul>
        <label className="mt-5 block text-sm font-semibold">
          Reason
          <textarea
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={500}
            rows={3}
            placeholder="For example: Asked members to pay outside GIG escrow."
            className="mt-2 w-full rounded-xl border border-[#d7e2de] p-3 text-sm font-normal outline-none focus:border-[#137a59]"
          />
        </label>
        {error && <p role="alert" className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        <div className="mt-6 flex justify-end gap-3">
          <button type="button" onClick={onClose} className="inline-flex min-h-11 items-center rounded-xl border border-[#d7e2de] bg-white px-5 text-sm font-semibold hover:bg-[#f2f6f5]">Cancel</button>
          <button type="submit" disabled={busy} className="inline-flex min-h-11 items-center rounded-xl bg-red-700 px-5 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60">
            {busy ? 'Suspending…' : 'Suspend account'}
          </button>
        </div>
      </form>
    </dialog>
  )
}

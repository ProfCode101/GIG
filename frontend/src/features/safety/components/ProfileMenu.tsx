import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { errorMessage } from '../../../shared/api/apiClient'
import { blockUser, getRelationship, reportUser, unblockUser } from '../api'
import { useLoad } from '../hooks'
import { reportReasons } from '../service'
import type { Relationship, ReportReason } from '../types'

type Props = { userId: string; fullName: string }

/** The ⋮ menu at the top of someone else's public profile: report or block them. */
export function ProfileMenu({ userId, fullName }: Props) {
  const relation = useLoad(`relationship|${userId}`, (signal) => getRelationship(userId, signal))
  const [open, setOpen] = useState(false)
  const [dialog, setDialog] = useState<'report' | 'block' | null>(null)
  const [notice, setNotice] = useState('')
  const menuRef = useRef<HTMLDivElement>(null)
  const firstName = fullName.split(' ')[0]

  useEffect(() => {
    if (!open) return
    function close(event: MouseEvent | KeyboardEvent) {
      if (event instanceof KeyboardEvent ? event.key === 'Escape' : !menuRef.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(''), 5000)
    return () => window.clearTimeout(timer)
  }, [notice])

  function choose(next: 'report' | 'block') {
    setOpen(false)
    setNotice('')
    setDialog(next)
  }

  async function unblock() {
    setOpen(false)
    try {
      relation.setData(await unblockUser(userId))
      setNotice(`You unblocked ${firstName}.`)
    } catch (cause) {
      setNotice(errorMessage(cause))
    }
  }

  const state = relation.data
  return (
    <div ref={menuRef} className="relative">
      <button
        type="button"
        aria-label={`More options for ${fullName}`}
        aria-haspopup="menu"
        aria-expanded={open}
        disabled={!state}
        onClick={() => setOpen((value) => !value)}
        className="grid size-11 place-items-center rounded-xl bg-white/70 text-xl leading-none font-bold text-[#03332b] hover:bg-white focus-visible:outline-2 focus-visible:outline-[#137a59] disabled:opacity-50"
      >
        ⋮
      </button>

      {open && state && (
        <div role="menu" className="absolute right-0 z-20 mt-2 w-60 overflow-hidden rounded-xl border border-[#d7e2de] bg-white py-1 text-sm shadow-lg">
          <MenuItem disabled={state.open_report} onClick={() => choose('report')}>
            <span aria-hidden="true">⚑</span>
            {state.open_report ? 'Reported · an admin is checking' : `Report ${firstName}`}
          </MenuItem>
          {state.blocked_by_me ? (
            <MenuItem onClick={() => void unblock()}><span aria-hidden="true">↺</span>Unblock {firstName}</MenuItem>
          ) : (
            <MenuItem danger onClick={() => choose('block')}><span aria-hidden="true">⊘</span>Block {firstName}</MenuItem>
          )}
        </div>
      )}

      {notice && <p role="status" className="absolute right-0 mt-2 w-64 rounded-xl bg-white p-3 text-xs font-semibold text-[#12684f] shadow-md">{notice}</p>}

      {dialog === 'block' && state && (
        <BlockDialog
          firstName={firstName}
          onClose={() => setDialog(null)}
          onBlocked={(next) => { relation.setData(next); setDialog(null); setNotice(`You blocked ${firstName}.`) }}
          userId={userId}
        />
      )}
      {dialog === 'report' && state && (
        <ReportDialog
          firstName={firstName}
          userId={userId}
          sharedJobs={state.shared_jobs}
          onClose={() => setDialog(null)}
          onReported={() => {
            relation.setData({ ...state, open_report: true })
            setDialog(null)
            setNotice('Thanks. Your report was sent to the GIG admins.')
          }}
        />
      )}
    </div>
  )
}

function MenuItem({ children, onClick, disabled = false, danger = false }: { children: ReactNode; onClick: () => void; disabled?: boolean; danger?: boolean }) {
  return (
    <button
      type="button"
      role="menuitem"
      disabled={disabled}
      onClick={onClick}
      className={`flex w-full items-center gap-3 px-4 py-2.5 text-left font-semibold hover:bg-[#f2f6f5] disabled:cursor-not-allowed disabled:font-normal disabled:text-[#526d65] disabled:hover:bg-white ${danger ? 'text-red-700' : 'text-[#03332b]'}`}
    >
      {children}
    </button>
  )
}

/** A centred modal dialog: Escape and the backdrop close it, focus stays inside while open. */
function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby="safety-dialog-title"
      onCancel={(event) => { event.preventDefault(); onClose() }}
      onClick={(event) => { if (event.target === ref.current) onClose() }}
      className="m-auto w-[min(32rem,calc(100%-2rem))] rounded-2xl p-0 text-[#03332b] backdrop:bg-[#03332b]/50"
    >
      <div className="p-6">
        <h2 id="safety-dialog-title" className="text-xl font-semibold">{title}</h2>
        {children}
      </div>
    </dialog>
  )
}

const primary = 'inline-flex min-h-11 items-center justify-center rounded-xl px-5 text-sm font-semibold disabled:opacity-60'
const secondary = `${primary} border border-[#d7e2de] bg-white hover:bg-[#f2f6f5]`

function BlockDialog({ userId, firstName, onClose, onBlocked }: { userId: string; firstName: string; onClose: () => void; onBlocked: (next: Relationship) => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function confirm() {
    setBusy(true)
    setError('')
    try {
      onBlocked(await blockUser(userId))
    } catch (cause) {
      setError(errorMessage(cause))
      setBusy(false)
    }
  }

  return (
    <Dialog title={`Block ${firstName}?`} onClose={onClose}>
      <ul className="mt-4 list-disc space-y-2 pl-5 text-sm leading-6 text-[#203c35]">
        <li>{firstName} can’t apply to your tasks, and you can’t apply to theirs.</li>
        <li>Their applications are hidden from your applicants list, and neither of you can hire the other.</li>
        <li>They aren’t told. You can unblock them any time from this menu or your Activity page.</li>
      </ul>
      {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      <div className="mt-6 flex justify-end gap-3">
        <button type="button" className={secondary} onClick={onClose}>Cancel</button>
        <button type="button" className={`${primary} bg-red-700 text-white hover:bg-red-800`} disabled={busy} onClick={() => void confirm()}>
          {busy ? 'Blocking…' : `Block ${firstName}`}
        </button>
      </div>
    </Dialog>
  )
}

function ReportDialog({ userId, firstName, sharedJobs, onClose, onReported }: {
  userId: string
  firstName: string
  sharedJobs: Relationship['shared_jobs']
  onClose: () => void
  onReported: () => void
}) {
  const [reason, setReason] = useState<ReportReason | ''>('')
  const [details, setDetails] = useState('')
  const [jobId, setJobId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const tooShort = details.trim().length < 10

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!reason) return setError('Choose what the problem is.')
    if (tooShort) return setError('Please describe what happened in at least 10 characters.')
    setBusy(true)
    setError('')
    try {
      await reportUser({ reported_user_id: userId, reason, details: details.trim(), job_id: jobId || null })
      onReported()
    } catch (cause) {
      setError(errorMessage(cause))
      setBusy(false)
    }
  }

  return (
    <Dialog title={`Report ${firstName}`} onClose={onClose}>
      <p className="mt-2 text-sm text-[#526d65]">Only GIG admins see reports. {firstName} won’t know who reported them.</p>
      <form onSubmit={(event) => void submit(event)} className="mt-5 space-y-5">
        <fieldset>
          <legend className="text-sm font-semibold">What’s the problem?</legend>
          <div className="mt-2 space-y-2">
            {reportReasons.map((option) => (
              <label key={option.code} className={`flex cursor-pointer gap-3 rounded-xl border p-3 text-sm ${reason === option.code ? 'border-[#2bad80] bg-[#e6f6f1]' : 'border-[#d7e2de] hover:bg-[#f2f6f5]'}`}>
                <input type="radio" name="reason" value={option.code} checked={reason === option.code} onChange={() => setReason(option.code)} className="mt-1 accent-[#12684f]" />
                <span>
                  <span className="block font-semibold">{option.label}</span>
                  <span className="text-xs text-[#526d65]">{option.help}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        {sharedJobs.length > 0 && (
          <label className="block text-sm font-semibold">
            Related task <span className="font-normal text-[#526d65]">(optional)</span>
            <select value={jobId} onChange={(event) => setJobId(event.target.value)} className="mt-2 h-11 w-full rounded-xl border border-[#d7e2de] bg-white px-3 text-sm font-normal">
              <option value="">Not about a specific task</option>
              {sharedJobs.map((job) => <option key={job.job_id} value={job.job_id}>{job.title}</option>)}
            </select>
          </label>
        )}

        <label className="block text-sm font-semibold">
          What happened?
          <textarea
            value={details}
            onChange={(event) => setDetails(event.target.value)}
            maxLength={2000}
            rows={4}
            placeholder="Describe what happened, with dates if you can."
            className="mt-2 w-full rounded-xl border border-[#d7e2de] p-3 text-sm font-normal outline-none focus:border-[#137a59]"
          />
          <span className="mt-1 block text-right text-xs font-normal text-[#526d65]">{details.length}/2000</span>
        </label>

        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        <div className="flex justify-end gap-3">
          <button type="button" className={secondary} onClick={onClose}>Cancel</button>
          <button type="submit" className={`${primary} bg-[#2bad80] text-[#032f26] hover:bg-[#239f76]`} disabled={busy}>
            {busy ? 'Sending…' : 'Send report'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

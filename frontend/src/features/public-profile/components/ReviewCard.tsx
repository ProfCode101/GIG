import { useState } from 'react'
import type { FormEvent } from 'react'
import { errorMessage } from '../../../shared/api/apiClient'
import { replyToReview } from '../api'
import { initials, shortDate } from '../service'
import type { PublicReview } from '../types'
import { Stars } from './Stars'

const MAX_REPLY = 500 // same limit as the backend (ReplyCreate in reviews/schemas.py)

type ReviewCardProps = {
  review: PublicReview
  /** True on my own profile: show the reply box. The backend still checks (403 for anyone else). */
  canReply?: boolean
}

/** One review on a public profile: who wrote it, for which task, stars, comment, tags and the reply. */
export function ReviewCard({ review, canReply = false }: ReviewCardProps) {
  // The saved reply (starts with the server's value), the text being typed, and the send status.
  const [reply, setReply] = useState(review.reply)
  const [draft, setDraft] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault() // stop the browser from reloading the page
    setSaving(true)
    setError('')
    try {
      // On success, show the reply the server saved; the box then disappears (one reply only).
      setReply((await replyToReview(review.id, draft.trim())).reply)
    } catch (cause) {
      setError(errorMessage(cause)) // e.g. "You have already replied to this review"
    } finally {
      setSaving(false)
    }
  }

  return (
    <article className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-full bg-[#baf3e9] text-xs font-semibold">
          {initials(review.reviewer_name)}
        </span>
        <div className="min-w-0">
          <p className="text-sm font-semibold">{review.reviewer_name}</p>
          <p className="truncate text-xs text-[#526d65]">{review.job_title} · {shortDate(review.posted_at)}</p>
        </div>
      </div>
      <p className="mt-3 text-sm">
        <Stars rating={review.rating} /> <span className="ml-1 font-semibold">{review.rating.toFixed(1)}</span>
        <span className="sr-only"> out of 5 stars</span>
      </p>
      {review.comment && <p className="mt-3 text-sm leading-6 text-[#203c35]">{review.comment}</p>}
      {review.tags.length > 0 && (
        <ul aria-label="Tags" className="mt-3 flex flex-wrap gap-2">
          {review.tags.map((tag) => (
            <li key={tag} className="rounded-full bg-[#f2f6f5] px-2.5 py-1 text-xs font-semibold">{tag}</li>
          ))}
        </ul>
      )}
      {/* The reply: everyone who opens the profile sees it */}
      {reply && (
        <div className="mt-4 rounded-xl border-l-4 border-[#2bad80] bg-[#f2f6f5] p-4 text-sm">
          <p className="text-xs font-semibold text-[#12684f]">↳ Reply</p>
          <p className="mt-1 whitespace-pre-wrap break-words text-[#203c35]">{reply}</p>
        </div>
      )}
      {/* The reply box: only on my own profile, and only until I have replied */}
      {canReply && !reply && (
        <form onSubmit={(event) => void send(event)} className="mt-4">
          <label htmlFor={`reply-${review.id}`} className="text-xs font-semibold">Reply to this review</label>
          <textarea
            id={`reply-${review.id}`}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            maxLength={MAX_REPLY}
            rows={3}
            disabled={saving}
            placeholder="Thank them, or explain your side. Everyone can read your reply."
            className="mt-1 w-full rounded-xl border border-[#d7e2de] p-3 text-sm outline-none focus:border-[#137a59] disabled:opacity-60"
          />
          <div className="mt-1 flex items-center justify-between gap-3 text-xs text-[#526d65]">
            <span>{draft.length}/{MAX_REPLY} · You can reply only once.</span>
            <button
              type="submit"
              disabled={saving || !draft.trim()}
              className="cursor-pointer rounded-lg bg-[#2bad80] px-3 py-1.5 font-semibold text-[#032f26] hover:bg-[#39c094] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {saving ? 'Sending…' : 'Reply'}
            </button>
          </div>
          {error && <p role="alert" className="mt-1 text-xs text-red-700">{error}</p>}
        </form>
      )}
      <p className="mt-3 inline-flex rounded-full border border-[#baf3e9] px-2.5 py-1 text-xs font-semibold text-[#12684f]">
        ✓ Verified task
      </p>
    </article>
  )
}

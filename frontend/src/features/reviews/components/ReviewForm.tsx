import { useState, type FormEvent } from 'react'
import { errorMessage } from '../../../shared/api/apiClient'
import { Avatar } from '../../../shared/components/Avatar'
import { useAccountSession } from '../../auth'
import { submitReview } from '../api'
import { counterpartRoleLabel, firstName } from '../format'
import { useReviewTags } from '../hooks'
import type { JobReviewState, ReviewRole } from '../types'
import { StarRating } from './StarRating'
import { LoadingNote } from './StatusNote'
import { TagChips } from './TagChips'

const maxCommentLength = 1000
const maxTags = 6

type ReviewFormProps = {
  job: JobReviewState
  onSubmitted: () => void
}

/** The form where I rate the other person after a task. */
export function ReviewForm({ job, onSubmitted }: ReviewFormProps) {
  const { session } = useAccountSession()
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [selectedTags, setSelectedTags] = useState<string[]>([])
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  // The tags depend on who I am reviewing: a client sees worker tags, and the other way round.
  const reviewedRole: ReviewRole = job.my_role === 'client' ? 'worker' : 'client'
  const { state: tagState, reload: reloadTags } = useReviewTags(reviewedRole)

  const counterpartName = job.counterpart_name ?? 'the other person'
  const counterpartFirstName = firstName(job.counterpart_name, 'them')
  const myFirstName = session.status === 'authenticated' ? firstName(session.account.full_name, '') : ''
  const heading = myFirstName
    ? `${myFirstName}, how was working with ${counterpartFirstName}?`
    : `How was working with ${counterpartFirstName}?`
  const directionLabel = job.my_role === 'client' ? 'Client → Freelancer' : 'Freelancer → Client'

  function toggleTag(code: string) {
    setSelectedTags((current) => {
      if (current.includes(code)) return current.filter((item) => item !== code)
      if (current.length >= maxTags) return current
      return [...current, code]
    })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (rating === 0) {
      setFormError('Choose a star rating before you submit.')
      return
    }
    setSubmitting(true)
    setFormError(null)
    try {
      await submitReview({
        job_id: job.job_id,
        rating,
        comment: comment.trim() || null,
        tags: selectedTags,
      })
      onSubmitted()
    } catch (error) {
      setFormError(errorMessage(error))
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-7">
      <span className="inline-block rounded-full bg-[#c9f1e2] px-3 py-1 text-xs font-semibold text-[#063830]">
        {directionLabel}
      </span>
      <h2 className="mt-4 text-2xl font-semibold text-[#03332b]">{heading}</h2>

      <div className="mt-4 flex items-center gap-3">
        <Avatar name={counterpartName} photoUrl={null} className="size-10 text-sm text-[#063830]" />
        <div className="min-w-0">
          <p className="truncate font-semibold">{counterpartName}</p>
          <p className="truncate text-sm text-[#526d65]">
            {counterpartRoleLabel(job.my_role)} on {job.job_title}
          </p>
        </div>
      </div>

      <div className="mt-6">
        <p className="text-sm font-semibold">Your overall experience</p>
        <StarRating value={rating} onChange={setRating} disabled={submitting} />
      </div>

      <div className="mt-5">
        <label htmlFor="review-comment" className="text-sm font-semibold">
          Your review
        </label>
        <textarea
          id="review-comment"
          rows={5}
          maxLength={maxCommentLength}
          value={comment}
          disabled={submitting}
          onChange={(event) => setComment(event.target.value)}
          placeholder="What was it like to work together? Be specific."
          className="mt-2 block w-full rounded-xl border border-[#c9d8d3] bg-white p-3 text-sm text-[#063830] placeholder:text-[#7c948c] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12684f]"
        />
        <p className="mt-1 text-right text-xs text-[#526d65]">
          {comment.length} / {maxCommentLength}
        </p>
      </div>

      <div className="mt-4">
        <p className="text-sm font-semibold">What stood out?</p>
        {tagState.status === 'loading' && <LoadingNote text="Loading tags…" />}
        {tagState.status === 'error' && (
          <p className="mt-2 text-sm text-[#526d65]">
            The tags didn’t load. You can still submit without them, or{' '}
            <button type="button" onClick={reloadTags} className="cursor-pointer font-semibold underline underline-offset-4">
              try again
            </button>
            .
          </p>
        )}
        {tagState.status === 'ready' && (
          <TagChips
            tags={tagState.data.items}
            selected={selectedTags}
            maxSelected={maxTags}
            disabled={submitting}
            onToggle={toggleTag}
          />
        )}
      </div>

      {formError && (
        <p role="alert" className="mt-5 rounded-xl border border-[#e3b4ae] bg-[#fdf1ef] p-3 text-sm text-[#7a2218]">
          {formError}
        </p>
      )}

      <button
        type="submit"
        disabled={submitting}
        className="mt-6 inline-flex min-h-12 w-full cursor-pointer items-center justify-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12684f] disabled:cursor-not-allowed disabled:opacity-60"
      >
        {submitting ? 'Submitting…' : `Submit review of ${counterpartFirstName}`}
      </button>
      <p className="mt-3 text-xs text-[#526d65]">Be honest, kind, and specific. Your review helps our community.</p>
    </form>
  )
}

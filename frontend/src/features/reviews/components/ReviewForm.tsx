import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../../shared/components/Button'
import type { ReviewDraft, ReviewTag } from '../types'
import { StarInput } from './StarRating'

// The review form: stars, optional tags, optional comment. It only collects input;
// the parent (ReviewPage) sends it to the server through useJobReview().submit.

const MAX_COMMENT = 1000 // same limit as the backend (schemas.py Comment)

type ReviewFormProps = {
  counterpartName: string
  tags: ReviewTag[]
  submitting: boolean
  onSubmit: (draft: Omit<ReviewDraft, 'job_id'>) => void
  /** Called on any change, e.g. to clear an error from the last attempt. */
  onEdit?: () => void
}

export function ReviewForm({ counterpartName, tags, submitting, onSubmit, onEdit }: ReviewFormProps) {
  // The form's own state: what the user has chosen so far. 0 stars = not chosen yet.
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [chosen, setChosen] = useState<string[]>([])
  const [problem, setProblem] = useState('')

  // Tick or untick a tag.
  function toggle(code: string) {
    onEdit?.()
    setChosen((current) => (current.includes(code) ? current.filter((item) => item !== code) : [...current, code]))
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault() // stop the browser from reloading the page
    // A rating is required; check it here so the user gets an instant message.
    if (!rating) {
      setProblem('Choose a star rating first.')
      return
    }
    setProblem('')
    onSubmit({ rating, comment: comment.trim() || null, tags: chosen })
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-6">
      <StarInput value={rating} onChange={(value) => { setRating(value); setProblem(''); onEdit?.() }} disabled={submitting} />

      {/* Tag buttons: green when a positive tag is ticked, red for a negative one */}
      {tags.length > 0 && (
        <fieldset disabled={submitting}>
          <legend className="text-sm font-semibold">What stood out? <span className="font-normal text-[#526d65]">(optional)</span></legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {tags.map((tag) => {
              const on = chosen.includes(tag.code)
              return (
                <button
                  key={tag.code}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(tag.code)}
                  className={`min-h-10 cursor-pointer rounded-full border px-4 text-sm font-semibold transition-colors ${
                    on
                      ? tag.is_positive ? 'border-[#2bad80] bg-[#e6f6f1] text-[#12684f]' : 'border-[#e5a3a3] bg-[#fdecec] text-[#9b2c2c]'
                      : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'
                  }`}
                >
                  {on ? '✓ ' : ''}{tag.label}
                </button>
              )
            })}
          </div>
        </fieldset>
      )}

      <div>
        <label htmlFor="review-comment" className="text-sm font-semibold">
          Your review <span className="font-normal text-[#526d65]">(optional)</span>
        </label>
        <textarea
          id="review-comment"
          value={comment}
          onChange={(event) => { setComment(event.target.value.slice(0, MAX_COMMENT)); onEdit?.() }}
          rows={5}
          disabled={submitting}
          placeholder={`How was working with ${counterpartName}? Others will read this on their profile.`}
          className="mt-2 w-full rounded-xl border border-[#d7e2de] bg-white px-4 py-3 text-sm leading-relaxed outline-none focus:border-[#137a59] disabled:opacity-60"
        />
        <p className="mt-1 flex justify-between gap-3 text-xs text-[#526d65]">
          <span>Don’t include phone numbers or email addresses.</span>
          <span>{comment.length}/{MAX_COMMENT}</span>
        </p>
      </div>

      {problem && <p role="alert" className="text-sm text-red-700">{problem}</p>}
      <Button type="submit" disabled={submitting}>{submitting ? 'Posting review…' : 'Post review'}</Button>
    </form>
  )
}

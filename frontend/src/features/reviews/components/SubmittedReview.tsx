import { Link } from 'react-router'
import { firstName, formatDate, humanizeTag } from '../format'
import type { JobReviewState, MyReview } from '../types'
import { StarsDisplay } from './StarRating'

function TagList({ tags }: { tags: string[] }) {
  if (tags.length === 0) return null
  return (
    <ul className="mt-3 flex flex-wrap gap-2">
      {tags.map((tag) => (
        <li key={tag} className="rounded-full bg-[#f3f7f6] px-3 py-1 text-xs font-semibold text-[#063830]">
          {humanizeTag(tag)}
        </li>
      ))}
    </ul>
  )
}

type SubmittedReviewProps = {
  job: JobReviewState
  review: MyReview
}

/** Shown after I have reviewed a task: my review, when it goes public, and theirs if it is revealed. */
export function SubmittedReview({ job, review }: SubmittedReviewProps) {
  const counterpartFirstName = firstName(job.counterpart_name, 'the other person')
  const theirReview = job.their_review

  let visibilityNote: string
  if (review.is_visible) {
    visibilityNote = `Your review is public on ${counterpartFirstName}’s profile.`
  } else if (review.visible_at) {
    visibilityNote = `Your review stays hidden until ${counterpartFirstName} reviews you too, or until ${formatDate(review.visible_at)}.`
  } else {
    visibilityNote = `Your review stays hidden until ${counterpartFirstName} reviews you too.`
  }

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-7">
        <h2 className="text-2xl font-semibold text-[#03332b]">Your review of {counterpartFirstName}</h2>
        <p className="mt-2 text-sm text-[#526d65]">{visibilityNote}</p>
        <div className="mt-4">
          <StarsDisplay value={review.rating} />
        </div>
        {review.comment && <p className="mt-3 whitespace-pre-line">{review.comment}</p>}
        <TagList tags={review.tags} />
      </div>

      {theirReview && (
        <div className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-7">
          <h2 className="text-xl font-semibold text-[#03332b]">What {counterpartFirstName} wrote about you</h2>
          <div className="mt-3 flex items-center gap-2 text-sm text-[#526d65]">
            <StarsDisplay value={theirReview.rating} />
            <span>{formatDate(theirReview.posted_at)}</span>
          </div>
          {theirReview.comment && <p className="mt-3 whitespace-pre-line">{theirReview.comment}</p>}
          <TagList tags={theirReview.tags} />
        </div>
      )}

      <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm font-semibold">
        {job.counterpart_user_id && (
          <Link to={`/profiles/${job.counterpart_user_id}`} className="underline underline-offset-4">
            See {counterpartFirstName}’s public profile
          </Link>
        )}
        <Link to="/reviews" className="underline underline-offset-4">
          Reviews still to write
        </Link>
      </div>
    </div>
  )
}

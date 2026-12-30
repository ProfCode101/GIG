import { initials, shortDate } from '../service'
import type { PublicReview } from '../types'
import { Stars } from './Stars'

/** One review on a public profile: who wrote it, for which task, stars, comment and tags. */
export function ReviewCard({ review }: { review: PublicReview }) {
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
      <p className="mt-3 inline-flex rounded-full border border-[#baf3e9] px-2.5 py-1 text-xs font-semibold text-[#12684f]">
        ✓ Verified task
      </p>
    </article>
  )
}

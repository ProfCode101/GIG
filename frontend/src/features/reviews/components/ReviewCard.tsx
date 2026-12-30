import type { ReactNode } from 'react'
import { StarDisplay } from './StarRating'

// A finished review on the review page (mine or theirs). Different from the public profile's ReviewCard.

type ReviewCardProps = {
  heading: string
  rating: number
  comment: string | null
  tags: string[]
  date: string
  /** A status line under the heading, e.g. whether the review is public yet. */
  status?: ReactNode
}

export function ReviewCard({ heading, rating, comment, tags, date, status }: ReviewCardProps) {
  return (
    <article className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold">{heading}</h3>
          {status && <div className="mt-1 text-sm">{status}</div>}
        </div>
        <time dateTime={date} className="text-xs text-[#526d65]">{new Date(date).toLocaleDateString(undefined, { dateStyle: 'medium' })}</time>
      </div>
      <p className="mt-3"><StarDisplay rating={rating} /></p>
      {comment && <p className="mt-2 text-sm leading-relaxed text-[#203c35]">{comment}</p>}
      {tags.length > 0 && (
        <ul aria-label="Tags" className="mt-3 flex flex-wrap gap-2">
          {tags.map((tag) => (
            <li key={tag} className="rounded-full bg-[#f2f6f5] px-2.5 py-1 text-xs font-semibold">{tag}</li>
          ))}
        </ul>
      )}
    </article>
  )
}

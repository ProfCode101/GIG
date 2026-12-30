import type { RatingSummary } from '../types'
import { Stars } from './Stars'

/** The rating box: the big average, and a bar per star showing its share of all reviews. */
export function RatingCard({ rating }: { rating: RatingSummary }) {
  return (
    <section aria-labelledby="rating-title" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <h2 id="rating-title" className="text-lg font-semibold">A reputation built on good work.</h2>
      {rating.count === 0 ? (
        <p className="mt-3 text-sm text-[#526d65]">No reviews yet. Ratings appear here after the first finished task.</p>
      ) : (
        <div className="mt-4 flex gap-5">
          <div className="shrink-0">
            <p className="text-5xl font-semibold tracking-tight">{rating.average?.toFixed(1)}</p>
            <Stars rating={rating.average} className="mt-1 block text-xs" />
            <p className="mt-1 text-xs text-[#526d65]">
              {rating.count} public review{rating.count === 1 ? '' : 's'}
            </p>
            <span className="sr-only">Average rating {rating.average} out of 5</span>
          </div>
          <ul className="flex-1 space-y-1.5 text-xs text-[#526d65]">
            {(['5', '4', '3', '2', '1'] as const).map((star) => {
              // e.g. 6 five-star reviews out of 8 -> 75% (count is never 0 here, so no division by zero)
              const share = Math.round((100 * rating.stars[star]) / rating.count)
              return (
                <li key={star} className="flex items-center gap-2">
                  <span className="w-3">{star}</span>
                  <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-[#e6eeeb]">
                    <span className="block h-full rounded-full bg-[#2bad80]" style={{ width: `${share}%` }} />
                  </span>
                  <span className="w-8 text-right">{share}%</span>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </section>
  )
}

import { Link } from 'react-router'
import { usePendingReviews } from '../hooks'

/** "Waiting for your review" on the dashboard. Shows nothing when there is nothing to review. */
export function PendingReviews() {
  const { items, error } = usePendingReviews(true)
  if (error) return <p role="alert" className="mt-6 text-sm text-red-700">{error}</p>
  if (!items || items.length === 0) return null

  return (
    <section aria-labelledby="pending-reviews-title" className="mt-8 rounded-2xl border border-[#f2d78a] bg-[#fffaf0] p-5">
      <h2 id="pending-reviews-title" className="font-semibold">
        ★ Waiting for your review ({items.length})
      </h2>
      <p className="mt-1 text-sm text-[#526d65]">Rate the people you worked with. Reviews close 14 days after payment.</p>
      <ul className="mt-3 divide-y divide-[#f2e2b5]">
        {items.map((item) => (
          <li key={item.job_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <p className="truncate font-medium">{item.job_title}</p>
              <p className="text-sm text-[#526d65]">
                Review {item.my_role === 'client' ? 'your worker' : 'your client'}{item.counterpart_name ? `, ${item.counterpart_name}` : ''}
              </p>
            </div>
            <Link
              to={`/reviews/${encodeURIComponent(item.job_id)}`}
              className="inline-flex min-h-10 items-center rounded-xl bg-[#2bad80] px-4 text-sm font-semibold text-[#032f26] hover:bg-[#39c094]"
            >
              Leave a review
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

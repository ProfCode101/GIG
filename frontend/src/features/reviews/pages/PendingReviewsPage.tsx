import { Link } from 'react-router'
import { PageShell } from '../components/PageShell'
import { ErrorNote, LoadingNote } from '../components/StatusNote'
import { counterpartRoleLabel, formatDate } from '../format'
import { usePendingReviews } from '../hooks'

/** Route: /reviews. The completed tasks I have not reviewed yet. */
export function PendingReviewsPage() {
  const { state, reload } = usePendingReviews()
  const title = 'Reviews to write'

  if (state.status === 'loading') {
    return (
      <PageShell title={title}>
        <LoadingNote text="Loading your tasks…" />
      </PageShell>
    )
  }

  if (state.status === 'error') {
    return (
      <PageShell title={title}>
        <ErrorNote message={state.message} signedOut={state.signedOut} onRetry={reload} />
      </PageShell>
    )
  }

  const pending = state.data.items

  return (
    <PageShell title={title} intro="Tasks where the payment has been released and you haven’t reviewed the other person yet.">
      {pending.length === 0 ? (
        <div className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-7">
          <p className="font-semibold text-[#03332b]">You’re all caught up.</p>
          <p className="mt-1 text-sm text-[#526d65]">When a payment is released, the task shows up here so you can review it.</p>
        </div>
      ) : (
        <ul className="space-y-3">
          {pending.map((item) => (
            <li key={item.job_id}>
              <Link
                to={`/reviews/jobs/${item.job_id}`}
                className="block rounded-2xl border border-[#d7e2de] bg-white p-5 hover:border-[#063830] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12684f]"
              >
                <p className="font-semibold text-[#03332b]">{item.job_title}</p>
                <p className="mt-1 text-sm text-[#526d65]">
                  Review {item.counterpart_name ?? 'the other person'} ({counterpartRoleLabel(item.my_role).toLowerCase()})
                </p>
                <p className="mt-1 text-xs text-[#526d65]">Payment released {formatDate(item.released_at)}</p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </PageShell>
  )
}

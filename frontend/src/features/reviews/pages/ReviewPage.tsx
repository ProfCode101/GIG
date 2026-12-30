import { Link, Navigate, useParams } from 'react-router'
import { useAccountSession } from '../../auth'
import { ReviewCard } from '../components/ReviewCard'
import { ReviewForm } from '../components/ReviewForm'
import { useJobReview } from '../hooks'

// The /reviews/:jobId page. What it shows depends on JobReviewState from the backend:
//   can_review          -> the form (ReviewForm)
//   my_review           -> my review, marked "Public" or "Posted, waiting" (double-blind)
//   their_review        -> their review of me (only after both are revealed)
//   none of the above   -> the reason I cannot review

const longDate = (iso: string) => new Date(iso).toLocaleDateString(undefined, { dateStyle: 'long' })

export function ReviewPage() {
  const { jobId } = useParams() // from the URL /reviews/:jobId
  const { session } = useAccountSession()
  // Pass the job id only once signed in, so no request is sent while logged out.
  const { state, tags, error, submitting, submit, clearError } = useJobReview(session.status === 'authenticated' ? jobId : undefined)

  if (session.status === 'signed_out') return <Navigate to="/auth" replace state={{ returnTo: `/reviews/${jobId}` }} />
  if (!state) {
    return error
      ? <div className="mx-auto max-w-3xl"><p role="alert" className="text-sm text-red-700">{error}</p></div>
      : <p role="status" className="mx-auto max-w-3xl text-sm text-[#526d65]">Loading review…</p>
  }

  // The other person's name, and links to their profile and mine.
  const name = state.counterpart_name ?? (state.my_role === 'client' ? 'your worker' : 'your client')
  const theirRole = state.my_role === 'client' ? 'worker' : 'client'
  const theirProfile = state.counterpart_user_id ? `/profiles/${state.counterpart_user_id}?role=${theirRole}` : null
  const myProfile = session.status === 'authenticated' ? `/profiles/${session.account.id}?role=${state.my_role}` : null

  return (
    <div className="mx-auto max-w-3xl">
      <div className="border-b border-[#d7e2de] pb-6">
        <p className="text-sm font-semibold text-[#12684f]">Review your {theirRole}</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{state.job_title}</h1>
        <p className="mt-3 text-sm text-[#526d65]">
          You worked with{' '}
          {theirProfile ? <Link to={theirProfile} className="font-semibold text-[#12684f] underline">{name}</Link> : <strong>{name}</strong>}
          {' '}as the {state.my_role}.
        </p>
      </div>

      <div className="mt-6 space-y-6">
        {/* 1. The form, only when the backend says I may review now */}
        {state.can_review && (
          <section aria-labelledby="write-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-8">
            <h2 id="write-title" className="text-xl font-semibold">How was working with {name}?</h2>
            <div className="mt-3 rounded-xl bg-[#f2f6f5] p-4 text-sm leading-relaxed text-[#526d65]">
              <p>
                Your rating and review will appear on {name}’s public profile. To keep reviews honest, neither of you sees
                the other’s review until you have both posted one
                {state.review_deadline ? `, or until reviews close on ${longDate(state.review_deadline)}` : ''}.
              </p>
              {state.they_reviewed && (
                <p className="mt-2 font-semibold text-[#12684f]">{name} has already reviewed you. Post yours to see what they said.</p>
              )}
            </div>
            <div className="mt-6">
              <ReviewForm counterpartName={name} tags={tags} submitting={submitting} onSubmit={(draft) => void submit(draft)} onEdit={clearError} />
            </div>
            {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
          </section>
        )}

        {/* 2. My review: always visible to me, even while still hidden from them */}
        {state.my_review && (
          <section aria-labelledby="mine-title">
            <h2 id="mine-title" className="sr-only">Your review</h2>
            <ReviewCard
              heading={`Your review of ${name}`}
              rating={state.my_review.rating}
              comment={state.my_review.comment}
              tags={state.my_review.tags}
              date={state.my_review.created_at}
              status={
                state.my_review.is_visible ? (
                  <span className="font-semibold text-[#12684f]">
                    ✓ Public{theirProfile && <> on <Link to={theirProfile} className="underline">{name}’s profile</Link></>}
                  </span>
                ) : (
                  <span className="text-[#7a5a00]">
                    Posted. It becomes public when {name} reviews you
                    {state.review_deadline ? `, or on ${longDate(state.review_deadline)}` : ''}.
                  </span>
                )
              }
            />
          </section>
        )}

        {/* 3. Their review of me: the backend sends it only after both are revealed */}
        {state.their_review && (
          <section aria-labelledby="theirs-title">
            <h2 id="theirs-title" className="sr-only">Their review of you</h2>
            <ReviewCard
              heading={`${state.their_review.reviewer_name}’s review of you`}
              rating={state.their_review.rating}
              comment={state.their_review.comment}
              tags={state.their_review.tags}
              date={state.their_review.posted_at}
              status={myProfile && <Link to={myProfile} className="font-semibold text-[#12684f] underline">See it on your public profile</Link>}
            />
          </section>
        )}

        {/* 4. Cannot review and nothing to show: explain why */}
        {!state.can_review && !state.my_review && (
          <div className="rounded-2xl border border-[#d7e2de] bg-white p-6">
            <p className="font-semibold">{state.reason ?? 'This task can’t be reviewed.'}</p>
            <Link to={`/payments/jobs/${state.job_id}/escrow`} className="mt-3 inline-block text-sm font-semibold text-[#12684f] underline">
              Back to the task
            </Link>
          </div>
        )}
      </div>
    </div>
  )
}

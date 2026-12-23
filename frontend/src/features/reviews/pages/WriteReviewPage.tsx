import { Link, Navigate, useParams } from 'react-router'
import { ReviewForm } from '../components/ReviewForm'
import { FairReviewNotice, PageShell } from '../components/PageShell'
import { ErrorNote, LoadingNote } from '../components/StatusNote'
import { SubmittedReview } from '../components/SubmittedReview'
import { useJobReviewState } from '../hooks'

const introText = 'Your project is complete. Share a thoughtful review to help the next collaboration start with trust.'

/** Route: /reviews/jobs/:jobId */
export function WriteReviewPage() {
  const { jobId } = useParams()
  if (!jobId) return <Navigate to="/reviews" replace />
  // The key makes React start fresh when the person opens a different task.
  return <ReviewScreen key={jobId} jobId={jobId} />
}

function ReviewScreen({ jobId }: { jobId: string }) {
  const { state, reload } = useJobReviewState(jobId)

  if (state.status === 'loading') {
    return (
      <PageShell title="Good work deserves good words.">
        <LoadingNote text="Loading your review…" />
      </PageShell>
    )
  }

  if (state.status === 'error') {
    return (
      <PageShell title="Good work deserves good words.">
        <ErrorNote message={state.message} signedOut={state.signedOut} onRetry={reload} />
      </PageShell>
    )
  }

  const job = state.data
  const eyebrow = `${job.job_title} / Project completed`

  if (job.my_review) {
    return (
      <PageShell eyebrow={eyebrow} title="Thank you for your review.">
        <SubmittedReview job={job} review={job.my_review} />
      </PageShell>
    )
  }

  if (job.can_review) {
    return (
      <PageShell eyebrow={eyebrow} title="Good work deserves good words." intro={introText}>
        <FairReviewNotice />
        <ReviewForm job={job} onSubmitted={reload} />
      </PageShell>
    )
  }

  return (
    <PageShell eyebrow={eyebrow} title="You can’t review this task yet.">
      <div className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-7">
        <p>{job.reason ?? 'Reviews open after the payment for the task has been released.'}</p>
        <Link to="/reviews" className="mt-4 inline-block text-sm font-semibold underline underline-offset-4">
          Reviews still to write
        </Link>
      </div>
    </PageShell>
  )
}

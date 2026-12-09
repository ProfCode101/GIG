import type { ReactNode } from 'react'
import { Button } from '../../../shared/components/Button'

type TaskPostingSummaryProps = {
  title: string
  deadline: string
  budget: string
  busy: boolean
  canSubmit: boolean
  feedback: ReactNode
}

const taka = new Intl.NumberFormat('en-BD', {
  style: 'currency',
  currency: 'BDT',
  maximumFractionDigits: 0,
  minimumFractionDigits: 0,
})

export function TaskPostingSummary({ title, deadline, budget, busy, canSubmit, feedback }: TaskPostingSummaryProps) {
  const deadlineDate = new Date(deadline)
  const deadlineLabel = Number.isFinite(deadlineDate.getTime())
    ? deadlineDate.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
    : null

  return (
    <aside aria-labelledby="task-summary-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6 lg:sticky lg:top-6">
      <p className="inline-flex rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
        Fixed-price project
      </p>
      <h2 id="task-summary-title" className="mt-5 text-lg leading-snug font-semibold break-words">
        {title.trim() || 'Project summary'}
      </h2>
      {deadlineLabel && <p className="mt-4 text-xs text-[#526d65]">Applications close {deadlineLabel}</p>}

      <dl className="mt-5 border-y border-[#d7e2de] py-5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <dt className="text-sm text-[#526d65]">Project budget</dt>
          <dd className="text-xl font-semibold break-all">
            {budget && Number.isFinite(Number(budget)) ? taka.format(Number(budget)) : '৳ —'}
          </dd>
        </div>
      </dl>

      {feedback && <div className="mt-5 space-y-2">{feedback}</div>}
      <Button type="submit" disabled={busy || !canSubmit} className="mt-5 w-full">
        <span aria-hidden="true">→</span>
        {busy ? 'Creating job…' : 'Post job'}
      </Button>
    </aside>
  )
}

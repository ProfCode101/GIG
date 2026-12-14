import type { ReactNode } from 'react'
import { Button } from '../../../shared/components/Button'

type TaskPostingSummaryProps = {
  title: string
  description: string
  skills: { id: number; name: string }[]
  category?: string
  location: string
  duration?: string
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

export function TaskPostingSummary({ title, description, skills, category, location, duration, deadline, budget, busy, canSubmit, feedback }: TaskPostingSummaryProps) {
  const deadlineDate = new Date(deadline)
  const deadlineLabel = Number.isFinite(deadlineDate.getTime())
    ? deadlineDate.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
    : null

  const details = [
    ['Category', category],
    ['Location', location],
    ['Application deadline', deadlineLabel],
    ['Duration', duration],
  ]

  return (
    <aside aria-labelledby="task-summary-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6 lg:sticky lg:top-6">
      <p className="inline-flex rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
        Fixed-price project
      </p>
      <h2 id="task-summary-title" className="mt-5 text-lg leading-snug font-semibold break-words">
        {title.trim() || 'Project summary'}
      </h2>
      {description.trim() && (
        <div className="mt-4">
          <h3 className="text-xs font-semibold text-[#526d65]">Project description</h3>
          <p className="mt-1 text-sm leading-relaxed whitespace-pre-wrap wrap-anywhere">{description.trim()}</p>
        </div>
      )}

      {skills.length > 0 && (
        <div className="mt-4">
          <h3 className="text-xs font-semibold text-[#526d65]">Skills you’re looking for</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {skills.map(({ id, name }) => (
              <li key={id} className="rounded-full bg-[#f2f6f5] px-2.5 py-1 text-xs font-semibold">{name}</li>
            ))}
          </ul>
        </div>
      )}

      <dl className="mt-5 divide-y divide-[#d7e2de] border-y border-[#d7e2de]">
        {details.map(([label, value]) => (
          <div key={label} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-3 py-3 text-sm">
            <dt className="text-[#526d65]">{label}</dt>
            <dd className="text-right font-medium wrap-anywhere">{value || '—'}</dd>
          </div>
        ))}
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-4">
          <dt className="text-sm text-[#526d65]">Project budget</dt>
          <dd className="text-xl font-semibold break-all">
            {budget && Number.isFinite(Number(budget)) ? taka.format(Number(budget)) : '৳ —'}
          </dd>
        </div>
      </dl>

      {feedback && <div className="mt-5 space-y-2">{feedback}</div>}
      <Button type="submit" disabled={busy || !canSubmit} className="mt-5 w-full">
        <span aria-hidden="true">→</span>
        {busy ? 'Preparing payment…' : 'Fund and Post Job'}
      </Button>
    </aside>
  )
}

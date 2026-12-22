import { lastMonthName, plural, shortDate, taka } from '../service'
import type { WorkerDashboard } from '../types'

function changeNote(earnings: WorkerDashboard['earnings']) {
  if (earnings.change_percent === null) {
    return earnings.this_month_taka > 0 ? `Nothing earned in ${lastMonthName()} to compare with` : 'Finish a task to start earning'
  }
  const arrow = earnings.change_percent >= 0 ? '↑' : '↓'
  return `${arrow} ${Math.abs(earnings.change_percent)}% compared with ${lastMonthName()}`
}

export function StatCards({ data }: { data: WorkerDashboard }) {
  const active = data.active_work.length
  const cards = [
    { label: 'Earnings this month', value: taka(data.earnings.this_month_taka), note: changeNote(data.earnings), highlight: false },
    {
      label: 'Pending in escrow',
      value: taka(data.earnings.pending_in_escrow_taka),
      note: data.earnings.pending_in_escrow_taka > 0 ? 'Your next payment is protected' : 'Nothing held for you right now',
      highlight: true,
    },
    {
      label: 'Active work',
      value: plural(active, 'project'),
      note: data.next_delivery_at ? `Next delivery · ${shortDate(data.next_delivery_at)}` : 'No deliveries due',
      highlight: false,
    },
  ]
  return (
    <dl className="mt-6 grid gap-4 sm:grid-cols-3">
      {cards.map((card) => (
        <div key={card.label} className={`rounded-2xl border p-5 ${card.highlight ? 'border-[#baf3e9] bg-[#c5f3e7]' : 'border-[#d7e2de] bg-white'}`}>
          <dt className="text-xs text-[#526d65]">{card.label}</dt>
          <dd className="mt-2 text-3xl font-semibold tracking-tight">{card.value}</dd>
          <dd className="mt-3 text-xs text-[#526d65]">{card.note}</dd>
        </div>
      ))}
    </dl>
  )
}

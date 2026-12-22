import { taka } from '../service'
import type { WorkerDashboard } from '../types'

const BAR_AREA = 160 // px, the tallest bar

/** Paid earnings per month. The current month (last bar) is the darker one and is labelled. */
export function EarningsChart({ months }: { months: WorkerDashboard['earnings_by_month'] }) {
  const highest = Math.max(...months.map((m) => m.amount_taka), 1)
  const range = months.length ? `${months[0].month} – ${months[months.length - 1].month}` : ''
  return (
    <section aria-labelledby="earnings-title" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <h2 id="earnings-title" className="text-lg font-semibold">Earnings at a glance</h2>
      <p className="mt-1 text-xs text-[#526d65]">Paid projects, {range}</p>

      <div className="mt-6 grid grid-cols-4 items-end gap-4" aria-hidden="true">
        {months.map((m, index) => {
          const current = index === months.length - 1
          const height = m.amount_taka > 0 ? Math.max(4, Math.round((m.amount_taka / highest) * BAR_AREA)) : 0
          return (
            <div key={m.month} className="flex flex-col items-center justify-end" style={{ height: BAR_AREA + 24 }} title={`${m.month}: ${taka(m.amount_taka)}`}>
              <span className="mb-1 text-xs font-semibold text-[#03332b]">{taka(m.amount_taka)}</span>
              <div
                className={`w-full rounded-t ${current ? 'bg-[#2bad80]' : 'bg-[#8fdcc0]'}`}
                style={{ height }}
              />
              {height === 0 && <div className="h-px w-full bg-[#d7e2de]" />}
            </div>
          )
        })}
      </div>
      <div className="mt-2 grid grid-cols-4 gap-4 border-t border-[#d7e2de] pt-2 text-center text-xs text-[#526d65]" aria-hidden="true">
        {months.map((m, index) => (
          <span key={m.month}>{m.month.split(' ')[0]}{index === months.length - 1 ? ' · This month' : ''}</span>
        ))}
      </div>

      <table className="sr-only">
        <caption>Paid earnings per month</caption>
        <thead><tr><th scope="col">Month</th><th scope="col">Earnings</th></tr></thead>
        <tbody>{months.map((m) => <tr key={m.month}><th scope="row">{m.month}</th><td>{taka(m.amount_taka)}</td></tr>)}</tbody>
      </table>
    </section>
  )
}

import { useState } from 'react'
import type { OfferSummary } from '../types'
import { offerStatusLabel } from '../service'

type OfferCardProps = {
  offer: OfferSummary
  busy: boolean
  onView: () => void
  onWithdraw: () => void
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf())
    ? 'Not available'
    : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function OfferCard({ offer, busy, onView, onWithdraw }: OfferCardProps) {
  const [confirming, setConfirming] = useState(false)
  const showConfirmation = confirming && offer.can_withdraw

  return (
    <article className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold">{offer.job_title}</h3>
          <p className="mt-1 text-sm text-[#526d65]">Sent {formatDate(offer.applied_at)}</p>
        </div>
        <span className="rounded-full bg-[#e6f6f1] px-3 py-1 text-xs font-semibold capitalize text-[#12684f]">{offerStatusLabel(offer.status)}</span>
      </div>
      <dl className="mt-5 grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
        <div><dt className="text-xs text-[#526d65]">Your offer</dt><dd className="mt-1 font-semibold">৳{offer.bid_taka.toLocaleString('en-BD')}</dd></div>
        <div><dt className="text-xs text-[#526d65]">Task budget</dt><dd className="mt-1 font-semibold">৳{offer.job_budget_taka.toLocaleString('en-BD')}</dd></div>
        <div><dt className="text-xs text-[#526d65]">Delivery estimate</dt><dd className="mt-1 font-semibold">{offer.delivery_value} {offer.delivery_unit}</dd></div>
        <div><dt className="text-xs text-[#526d65]">Apply by</dt><dd className="mt-1 font-medium">{formatDate(offer.deadline_at)}</dd></div>
      </dl>
      <div className="mt-5 flex flex-wrap gap-3">
        <button type="button" onClick={onView} className="min-h-10 rounded-xl border border-[#b8d5ca] px-4 text-sm font-semibold hover:bg-[#e6f6f1]">
          View offer
        </button>
        {offer.can_withdraw && !showConfirmation && (
          <button type="button" onClick={() => setConfirming(true)} className="min-h-10 rounded-xl px-4 text-sm font-semibold text-red-700 hover:bg-red-50">
            Withdraw offer
          </button>
        )}
      </div>
      {showConfirmation && (
        <div className="mt-4 rounded-xl bg-amber-50 p-4">
          <p className="text-sm text-amber-950">Withdraw this offer? The client will no longer be able to consider it.</p>
          <div className="mt-3 flex gap-3">
            <button type="button" onClick={onWithdraw} disabled={busy} className="min-h-10 rounded-xl bg-red-700 px-4 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60">
              {busy ? 'Withdrawing…' : 'Confirm withdrawal'}
            </button>
            <button type="button" onClick={() => setConfirming(false)} disabled={busy} className="min-h-10 rounded-xl px-4 text-sm font-semibold hover:bg-white disabled:opacity-60">
              Keep offer
            </button>
          </div>
        </div>
      )}
    </article>
  )
}

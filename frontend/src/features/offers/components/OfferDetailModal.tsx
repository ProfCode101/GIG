import { useOfferDetail } from '../hooks'
import { offerStatusLabel } from '../service'

type OfferDetailModalProps = {
  offerId: string
  onClose: () => void
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf())
    ? 'Not available'
    : date.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
}

export function OfferDetailModal({ offerId, onClose }: OfferDetailModalProps) {
  const { offer, loading, error } = useOfferDetail(offerId)

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-[#032f26]/55 p-0 sm:items-center sm:p-6" role="presentation">
      <section role="dialog" aria-modal="true" aria-labelledby="offer-detail-title" className="max-h-[90dvh] w-full max-w-xl overflow-y-auto rounded-t-3xl bg-[#f7faf9] p-5 shadow-2xl sm:rounded-3xl sm:p-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#12684f]">Offer details</p>
            <h2 id="offer-detail-title" className="mt-2 text-2xl font-semibold">Your offer</h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Close offer details" className="grid size-10 shrink-0 place-items-center rounded-full border border-[#d7e2de] bg-white text-xl hover:bg-[#e6f6f1]">×</button>
        </div>
        {loading && <p role="status" className="mt-6 text-sm text-[#526d65]">Loading offer…</p>}
        {error && <p role="alert" className="mt-6 rounded-xl bg-red-50 p-4 text-sm text-red-800">{error}</p>}
        {offer && (
          <div className="mt-6">
            <h3 className="text-xl font-semibold">{offer.job_title}</h3>
            <p className="mt-2 text-sm text-[#526d65]">
              Sent {formatDate(offer.applied_at)} · <span className="font-semibold capitalize text-[#12684f]">{offerStatusLabel(offer.status)}</span>
            </p>
            <dl className="mt-5 grid grid-cols-2 gap-4 rounded-2xl bg-white p-4 text-sm">
              <div><dt className="text-xs text-[#526d65]">Your offer</dt><dd className="mt-1 font-semibold">৳{offer.bid_taka.toLocaleString('en-BD')}</dd></div>
              <div><dt className="text-xs text-[#526d65]">Task budget</dt><dd className="mt-1 font-semibold">৳{offer.job_budget_taka.toLocaleString('en-BD')}</dd></div>
              <div><dt className="text-xs text-[#526d65]">Delivery estimate</dt><dd className="mt-1 font-semibold">{offer.delivery_value} {offer.delivery_unit}</dd></div>
              <div><dt className="text-xs text-[#526d65]">Task status</dt><dd className="mt-1 font-semibold capitalize">{offer.job_status.replaceAll('_', ' ')}</dd></div>
            </dl>
            <h4 className="mt-6 text-sm font-semibold">Your message</h4>
            <p className="mt-2 whitespace-pre-wrap rounded-xl border border-[#d7e2de] bg-white p-4 text-sm leading-relaxed text-[#435f57]">{offer.message}</p>
            {offer.rejection_reason && <p className="mt-4 rounded-xl bg-red-50 p-4 text-sm text-red-800"><strong>Client’s note:</strong> {offer.rejection_reason}</p>}
            {offer.withdrawn_at && <p className="mt-4 text-xs text-[#526d65]">Withdrawn {formatDate(offer.withdrawn_at)}.</p>}
          </div>
        )}
      </section>
    </div>
  )
}

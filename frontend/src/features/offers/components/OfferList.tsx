import type { OfferSummary } from '../types'
import { OfferCard } from './OfferCard'

type OfferListProps = {
  offers: OfferSummary[]
  withdrawingId: string | null
  onView: (offerId: string) => void
  onWithdraw: (offerId: string) => void
}

export function OfferList({ offers, withdrawingId, onView, onWithdraw }: OfferListProps) {
  return (
    <div className="space-y-4">
      {offers.map((offer) => (
        <OfferCard
          key={offer.application_id}
          offer={offer}
          busy={withdrawingId === offer.application_id}
          onView={() => onView(offer.application_id)}
          onWithdraw={() => onWithdraw(offer.application_id)}
        />
      ))}
    </div>
  )
}

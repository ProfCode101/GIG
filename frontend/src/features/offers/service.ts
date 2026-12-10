import type { OfferDraft, OfferRequest, OfferStatus } from './types'

export function toOfferRequest(draft: OfferDraft): OfferRequest {
  return {
    message: draft.message.trim(),
    bid_taka: draft.bid ? Number(draft.bid) : null,
    delivery_value: draft.deliveryValue ? Number(draft.deliveryValue) : null,
    delivery_unit: draft.deliveryValue ? draft.deliveryUnit : null,
  }
}

export function offerStatusLabel(status: OfferStatus): string {
  return status.replaceAll('_', ' ')
}

import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { OfferDetail, OfferFilter, OfferListResponse, OfferRequest } from './types'

export function submitOffer(jobId: string, payload: OfferRequest): Promise<OfferDetail> {
  return apiPost(`/worker/tasks/${encodeURIComponent(jobId)}/apply`, payload)
}

export function listOffers(status: OfferFilter, limit = 20, offset = 0): Promise<OfferListResponse> {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (status !== 'all') params.set('status', status)
  return apiGet(`/worker/applications?${params.toString()}`)
}

export function getOffer(offerId: string): Promise<OfferDetail> {
  return apiGet(`/worker/applications/${encodeURIComponent(offerId)}`)
}

export function withdrawOffer(offerId: string): Promise<OfferDetail> {
  return apiPost(`/worker/applications/${encodeURIComponent(offerId)}/withdraw`)
}

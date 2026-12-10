export type OfferStatus = 'pending' | 'withdrawn' | 'accepted' | 'rejected'

export type OfferFilter = OfferStatus | 'all'

export type OfferRequest = {
  message: string
  bid_taka: number | null
  delivery_value: number | null
  delivery_unit: 'hours' | 'days' | 'weeks' | 'months' | null
}

export type OfferSummary = {
  application_id: string
  job_id: string
  job_title: string
  job_status: string
  status: OfferStatus
  bid_taka: number
  job_budget_taka: number
  delivery_value: number
  delivery_unit: string
  applied_at: string
  deadline_at: string
  can_withdraw: boolean
}

export type OfferListResponse = {
  items: OfferSummary[]
  total: number
  limit: number
  offset: number
}

export type OfferDetail = {
  application_id: string
  job_id: string
  job_title: string
  job_status: string
  status: OfferStatus
  bid_taka: number
  job_budget_taka: number
  delivery_value: number
  delivery_unit: string
  applied_at: string
  withdrawn_at: string | null
  can_withdraw: boolean
  message: string
  rejection_reason: string | null
}

export type OfferDraft = {
  message: string
  bid: string
  deliveryValue: string
  deliveryUnit: OfferRequest['delivery_unit']
}

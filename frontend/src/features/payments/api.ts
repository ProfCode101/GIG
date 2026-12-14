import { apiGet, apiPost } from '../../shared/api/apiClient'
export interface Funding {
  checkout_available: boolean; job_id: string; title: string; job_status: string; budget_poisha: number
  payment_id: string | null; payment_status: string | null; amount_poisha: number | null
}
export const getFunding = (id: string) => apiGet<Funding>(`/payments/jobs/${id}`)
export const startCheckout = (id: string) => apiPost<{ checkout_url: string }>(`/payments/jobs/${id}/checkout`)

export const reconcileFunding = (id: string) => apiPost<Funding>(`/payments/jobs/${id}/reconcile`)

import type { EscrowWorkspace } from './types'
export const getEscrow = (id: string) => apiGet<EscrowWorkspace>(`/payments/jobs/${id}/escrow`)
export const escrowAction = (id: string, action: string, body?: unknown) => apiPost<EscrowWorkspace>(`/payments/jobs/${id}/${action}`, body)

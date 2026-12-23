export interface EscrowWorkspace {
  chat_available: boolean; simulation: boolean; job_id: string; title: string; job_status: string; role: 'client' | 'worker'
  escrow_status: string | null; held_poisha: number; agreed_price_poisha: number | null
  commission_poisha: number; worker_earnings_poisha: number; delivery_note: string | null
  payout_status: string | null
  proposals: { id: string; worker_name: string; bid_poisha: number; status: string; cover_letter: string }[]
  refunds: { id: string; amount_poisha: number; status: string; reason: string; simulated: boolean }[]
}

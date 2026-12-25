import { JobChat } from '../../chat/components/JobChat'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { getEscrow, escrowAction } from '../api'
import type { EscrowWorkspace } from '../types'
import { Button } from '../../../shared/components/Button'
import { errorMessage } from '../../../shared/api/apiClient'

const money = (value: number) => `৳${(value / 100).toLocaleString('en-BD')}`

export function EscrowPage() {
  const { jobId = '' } = useParams()
  const [state, setState] = useState<EscrowWorkspace | null>(null)
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let active = true
    getEscrow(jobId).then(value => { if (active) setState(value) }).catch(e => { if (active) setError(errorMessage(e)) })
    return () => { active = false }
  }, [jobId])
  async function act(action: string, body?: unknown) {
    if (busy) return
    setBusy(true); setError('')
    try { setState(await escrowAction(jobId, action, body)) }
    catch (e) { setError(errorMessage(e)) }
    finally { setBusy(false) }
  }
  return <section className="mx-auto max-w-3xl rounded-2xl border border-[#d7e2de] bg-white p-6 sm:p-8">
    <p className="text-xs font-semibold uppercase text-[#526d65]">Sandbox escrow · simulated funds</p>
    <h1 className="mt-3 text-3xl font-semibold">{state?.title || 'Job workspace'}</h1>
    <p className="mt-3 text-sm text-[#526d65]">Payments use shurjoPay sandbox. Withdrawals and refunds below are simulations; no money is transferred.</p>
    {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
    {!state && !error && <p role="status" className="mt-4">Loading escrow…</p>}
    {state && <>
      <div className="mt-5 rounded-xl bg-[#e6f6f1] p-4 text-sm">
        <p>Job: <strong>{state.job_status.replaceAll('_', ' ')}</strong> · Escrow: {state.escrow_status?.replaceAll('_', ' ') || 'Not funded'}</p>
        <p className="mt-2">Held: {money(state.held_poisha)} · Commission: {money(state.commission_poisha)} · Worker earnings: {money(state.worker_earnings_poisha)}</p>
        {state.agreed_price_poisha !== null && <p className="mt-2">Agreed price: {money(state.agreed_price_poisha)}</p>}
      </div>
      {state.delivery_note && <div className="mt-5"><h2 className="font-semibold">Submitted work</h2><p className="mt-2 whitespace-pre-wrap text-sm">{state.delivery_note}</p></div>}
      {state.role === 'client' && state.job_status === 'posted' && <Link className="mt-5 block font-semibold text-[#12684f] underline" to={`/payments/jobs/${jobId}`}>Fund this job</Link>}
      {state.role === 'client' && state.job_status === 'funded' && <div className="mt-6">
        <h2 className="text-lg font-semibold">Hire a worker</h2>
        {!state.proposals.some(p => p.status === 'pending') && <p className="mt-2 text-sm text-[#526d65]">Waiting for worker applications.</p>}
        {state.proposals.filter(p => p.status === 'pending').map(p => <div key={p.id} className="mt-3 rounded-xl border border-[#d7e2de] p-4">
          <p className="font-semibold">{p.worker_name} · {money(p.bid_poisha)}</p><p className="mt-2 whitespace-pre-wrap text-sm">{p.cover_letter}</p>
          <Button className="mt-3" disabled={busy} onClick={() => void act('hire', { proposal_id: p.id })}>Hire worker</Button>
        </div>)}
      </div>}
      {state.role === 'worker' && state.job_status === 'assigned' && <Button className="mt-5" disabled={busy} onClick={() => void act('start')}>Start work</Button>}
      {state.role === 'worker' && state.job_status === 'in_progress' && <form className="mt-5" onSubmit={e => { e.preventDefault(); void act('complete', { note: note.trim() }) }}>
        <label className="block text-sm font-semibold" htmlFor="delivery-note">Describe your completed work</label>
        <textarea id="delivery-note" className="mt-2 min-h-32 w-full rounded-xl border border-[#d7e2de] p-3" value={note} onChange={e => setNote(e.target.value)} required maxLength={5000} />
        <Button className="mt-3" type="submit" disabled={busy || !note.trim()}>Submit work for approval</Button>
      </form>}
      {state.role === 'worker' && state.job_status === 'completed' && <p role="status" className="mt-5 text-sm">Waiting for client approval. Your earnings remain in escrow.</p>}
      {state.role === 'client' && state.job_status === 'completed' && <div className="mt-5"><p className="text-sm text-[#526d65]">Approve only after reviewing the work. Approval releases worker earnings after commission.</p><Button className="mt-3" disabled={busy} onClick={() => void act('approve')}>Approve work and release funds</Button></div>}
      {state.role === 'client' && ['funded', 'assigned'].includes(state.job_status) && <div className="mt-6 border-t border-[#d7e2de] pt-4"><p className="text-sm text-[#526d65]">Cancellation before work starts refunds the remaining job budget. Gateway charges are excluded.</p><Button className="mt-3" variant="secondary" disabled={busy} onClick={() => void act('cancel-refund')}>Cancel job and simulate refund</Button></div>}
      {state.role === 'worker' && state.job_status === 'payment_released' && <div className="mt-5"><p className="text-sm">{state.payout_status === 'succeeded' ? 'Simulated payout completed. No real money was sent.' : 'Released earnings are available for a simulated withdrawal.'}</p>{!state.payout_status && state.worker_earnings_poisha > 0 && <Button className="mt-3" disabled={busy} onClick={() => void act('simulate-payout')}>Simulate withdrawal of {money(state.worker_earnings_poisha)}</Button>}</div>}
      {state.job_status === 'payment_released' && <Link className="mt-5 inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094]" to={`/reviews/${jobId}`}>★ Rate and review the {state.role === 'client' ? 'worker' : 'client'}</Link>}
      {state.refunds.length > 0 && <div className="mt-6"><h2 className="font-semibold">Refund records</h2><ul className="mt-2 space-y-2 text-sm">{state.refunds.map(r => <li key={r.id}>{money(r.amount_poisha)} · {r.reason.replaceAll('_', ' ')} · {r.status} {r.simulated && '(simulated)'}{state.role === 'client' && ['pending', 'manual_review', 'failed_retryable'].includes(r.status) && <Button className="ml-3" variant="secondary" disabled={busy} onClick={() => void act(`refunds/${r.id}/simulate`)}>Simulate refund</Button>}</li>)}</ul></div>}
      <Button className="mt-5" variant="secondary" disabled={busy} onClick={async () => { setBusy(true); setError(''); try { setState(await getEscrow(jobId)) } catch (e) { setError(errorMessage(e)) } finally { setBusy(false) } }}>Refresh status</Button>
    </>}
    {state?.chat_available && <JobChat key={jobId} jobId={jobId} />}
    <Link className="mt-5 block text-sm font-semibold text-[#12684f] underline" to="/dashboard">Back to dashboard</Link>
  </section>
}

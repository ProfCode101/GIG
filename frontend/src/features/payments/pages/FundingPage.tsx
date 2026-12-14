import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { errorMessage } from '../../../shared/api/apiClient'
import { getFunding, reconcileFunding, startCheckout, type Funding } from '../api'

export function FundingPage() {
  const { jobId = '' } = useParams()
  const [funding, setFunding] = useState<Funding | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const refresh = () => getFunding(jobId).then(setFunding).catch(e => setError(errorMessage(e)))
  useEffect(() => {
    let active = true
    const check = () => getFunding(jobId).then(value => { if (active) setFunding(value) }).catch(e => { if (active) setError(errorMessage(e)) })
    void check()
    const timer = window.setInterval(check, 5000)
    return () => { active = false; window.clearInterval(timer) }
  }, [jobId])
  async function pay() {
    setBusy(true); setError('')
    try { const result = await startCheckout(jobId); window.location.assign(result.checkout_url) }
    catch (e) { setError(errorMessage(e)); setBusy(false); void refresh() }
  }
  const funded = funding?.payment_status === 'succeeded'
  return <section className="mx-auto max-w-xl rounded-2xl border border-[#d7e2de] bg-white p-6 sm:p-8">
    <p className="text-xs font-semibold uppercase text-[#526d65]">Client workspace / Funding</p>
    <h1 className="mt-3 text-3xl font-semibold">{funded ? 'Payment confirmed' : 'Fund your job'}</h1>
    {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
    {!funding ? <p role="status" className="mt-4">Loading funding details…</p> : <>
      <h2 className="mt-5 text-lg font-semibold">{funding.title}</h2>
      <p className="mt-2">Budget: ৳{(funding.budget_poisha / 100).toLocaleString('en-BD')}</p>
      {funding.amount_poisha !== null && <p className="mt-2">Checkout total including gateway charge: ৳{(funding.amount_poisha / 100).toLocaleString('en-BD')}</p>}
      <p role="status" className="mt-4 text-sm text-[#526d65]">{funded ? 'Payment was received. Open the job workspace to manage work, escrow and refund status.' : funding.payment_status === 'pending' ? 'Awaiting gateway confirmation. This page checks automatically. If you closed checkout, contact support before making another payment.' : 'Continue to shurjoPay sandbox to fund this job using test payment details.'}</p>
      {funding.job_status === 'posted' && (funding.checkout_available || funding.payment_status === 'pending') && <Button className="mt-5" disabled={busy} onClick={pay}>{busy ? 'Opening checkout…' : funding.payment_status === 'pending' ? 'Resume sandbox checkout' : 'Fund with shurjoPay sandbox'}</Button>}
    </>}
    {funding?.payment_status === 'pending' && <Button className="mt-4" variant="secondary" disabled={busy} onClick={async () => { setBusy(true); setError(''); try { setFunding(await reconcileFunding(jobId)) } catch (e) { setError(errorMessage(e)) } finally { setBusy(false) } }}>Check with payment gateway</Button>}
    {funded && <Link to={`/payments/jobs/${jobId}/escrow`} className="mt-5 block font-semibold text-[#12684f] underline">Open job and escrow workspace</Link>}
    <Link to="/dashboard" className="mt-6 block text-sm font-semibold text-[#12684f] underline">Back to dashboard</Link>
  </section>
}

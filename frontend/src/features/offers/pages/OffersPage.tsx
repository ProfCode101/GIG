import { useState } from 'react'
import { Link } from 'react-router'
import { withdrawOffer } from '../api'
import { OfferDetailModal } from '../components/OfferDetailModal'
import { OfferList } from '../components/OfferList'
import { useOffers } from '../hooks'
import type { OfferFilter } from '../types'

const buttonClass =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

function AccessMessage({ error }: { error: string }) {
  const isSignIn = error.includes('Please sign in')
  return (
    <div role="alert" className="rounded-2xl border border-[#d7e2de] bg-white p-6 sm:p-8">
      <h2 className="text-xl font-semibold">{isSignIn ? 'Sign in to view your applications' : 'Worker verification required'}</h2>
      <p className="mt-2 text-sm leading-relaxed text-[#526d65]">{error}</p>
      <Link to={isSignIn ? '/auth' : '/verification'} className="mt-5 inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#239f76]">
        {isSignIn ? 'Sign in' : 'Continue verification'}
      </Link>
    </div>
  )
}

export function OffersPage() {
  const offers = useOffers()
  const [offerToView, setOfferToView] = useState<string | null>(null)
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null)
  const [withdrawError, setWithdrawError] = useState('')
  const accessBlocked = offers.error.includes('Please sign in') || offers.error.includes('identity must be verified')
  const currentPage = Math.floor(offers.offset / offers.pageSize) + 1

  async function handleWithdraw(offerId: string) {
    setWithdrawingId(offerId)
    setWithdrawError('')
    try {
      await withdrawOffer(offerId)
      offers.refresh()
    } catch (error) {
      setWithdrawError(error instanceof Error ? error.message : 'Unable to withdraw this offer.')
    } finally {
      setWithdrawingId(null)
    }
  }

  return (
    <section aria-labelledby="offers-title">
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#baf3e9] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-[#063830]">Worker workspace</span>
          <h1 id="offers-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">My applications</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">Track the applications you’ve sent and see when clients respond.</p>
        </div>
        <div className="flex gap-3">
          <Link to="/tasks" className={buttonClass}>Find tasks</Link>
          <button type="button" onClick={offers.refresh} disabled={offers.loading} className={buttonClass}>Refresh</button>
        </div>
      </div>

      {accessBlocked ? (
        <div className="mt-6"><AccessMessage error={offers.error} /></div>
      ) : (
        <>
          <div className="mt-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold">Applications you’ve sent</h2>
              <p className="mt-1 text-sm text-[#526d65]">You can withdraw an application while it is still pending.</p>
            </div>
            <label className="text-sm font-semibold">
              Filter status
              <select value={offers.status} onChange={(event) => offers.setStatus(event.target.value as OfferFilter)} className="mt-2 block h-11 min-w-44 rounded-xl border border-[#d7e2de] bg-white px-3 text-sm">
                <option value="all">All offers</option>
                <option value="pending">Pending</option>
                <option value="accepted">Accepted</option>
                <option value="rejected">Rejected</option>
                <option value="withdrawn">Withdrawn</option>
              </select>
            </label>
          </div>
          {withdrawError && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-4 text-sm text-red-800">{withdrawError}</p>}
          {offers.loading ? (
            <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading your offers…</div>
          ) : offers.error ? (
            <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{offers.error}</p>
          ) : offers.offers.items.length ? (
            <>
              <div className="mt-5">
                <OfferList offers={offers.offers.items} withdrawingId={withdrawingId} onView={setOfferToView} onWithdraw={(id) => void handleWithdraw(id)} />
              </div>
              <div className="mt-6 flex items-center justify-between gap-4">
                <button type="button" className={buttonClass} disabled={offers.offset === 0 || offers.loading} onClick={() => offers.setOffset(Math.max(0, offers.offset - offers.pageSize))}>Previous</button>
                <span className="text-sm text-[#526d65]">Page {currentPage}</span>
                <button type="button" className={buttonClass} disabled={offers.offset + offers.pageSize >= offers.offers.total || offers.loading} onClick={() => offers.setOffset(offers.offset + offers.pageSize)}>Next</button>
              </div>
            </>
          ) : (
            <div className="mt-5 rounded-2xl border border-dashed border-[#b8d5ca] bg-white p-10 text-center">
              <h3 className="text-lg font-semibold">No applications yet</h3>
              <p className="mt-2 text-sm text-[#526d65]">When you apply for a job, your application will appear here.</p>
              <Link to="/tasks" className="mt-4 inline-block text-sm font-semibold text-[#12684f] hover:underline">Browse available tasks</Link>
            </div>
          )}
        </>
      )}
      {offerToView && <OfferDetailModal offerId={offerToView} onClose={() => setOfferToView(null)} />}
    </section>
  )
}

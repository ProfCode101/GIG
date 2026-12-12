import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { submitOffer } from '../api'
import { toOfferRequest } from '../service'
import type { OfferDraft, OfferRequest } from '../types'

type OfferFormProps = {
  jobId: string
  budgetTaka: number
  onSubmitted?: () => void
}

const fieldClass =
  'mt-2 block h-11 w-full rounded-xl border border-[#d7e2de] bg-white px-3 text-sm focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]'

const initialDraft: OfferDraft = { message: '', deliveryValue: '', deliveryUnit: null }

export function OfferForm({ jobId, budgetTaka, onSubmitted }: OfferFormProps) {
  const [draft, setDraft] = useState(initialDraft)
  const [error, setError] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [sending, setSending] = useState(false)

  function update<K extends keyof OfferDraft>(key: K, value: OfferDraft[K]) {
    setDraft((current) => ({ ...current, [key]: value }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (Boolean(draft.deliveryValue) !== Boolean(draft.deliveryUnit)) {
      setError('Choose both a delivery estimate and its time unit, or leave both blank.')
      return
    }

    const request: OfferRequest = toOfferRequest(draft)

    setSending(true)
    try {
      await submitOffer(jobId, request)
      setSubmitted(true)
      onSubmitted?.()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to send your offer.')
    } finally {
      setSending(false)
    }
  }

  if (submitted) {
    return (
      <div role="status" className="rounded-2xl bg-[#e6f6f1] p-5">
        <h3 className="font-semibold text-[#063830]">Application sent</h3>
        <p className="mt-1 text-sm text-[#435f57]">You can follow the client’s response in your applications.</p>
        <Link to="/offers" className="mt-3 inline-block text-sm font-semibold text-[#12684f] underline underline-offset-2">View my applications</Link>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-2xl border border-[#d7e2de] bg-white p-5 shadow-sm sm:p-6">
      <h2 className="text-xl font-semibold">Make a thoughtful introduction</h2>
      <p className="mt-2 text-sm leading-relaxed text-[#526d65]">Tell the client why you’re a good fit and how you’ll approach this work.</p>

      <div className="mt-5 rounded-xl bg-[#e6f6f1] p-4">
        <p className="text-sm font-semibold text-[#12684f]">Verified worker · Ready to apply</p>
        <p className="mt-1 text-xs leading-relaxed text-[#435f57]">This job has a fixed budget. Applying does not change the price.</p>
      </div>

      <div className="mt-5 flex items-center justify-between rounded-xl border border-[#e5ece9] px-4 py-3">
        <span className="text-sm text-[#526d65]">Fixed job budget</span>
        <span className="text-lg font-semibold text-[#063830]">৳{budgetTaka.toLocaleString('en-BD')}</span>
      </div>

      <label htmlFor="offer-message" className="mt-5 block text-sm font-semibold">Introduction message</label>
      <textarea
        id="offer-message"
        required
        maxLength={1000}
        rows={5}
        value={draft.message}
        onChange={(event) => update('message', event.target.value)}
        placeholder="Share your relevant experience and how you’ll handle the task."
        className="mt-2 block w-full resize-y rounded-xl border border-[#d7e2de] bg-white px-3.5 py-3 text-sm leading-relaxed focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]"
      />
      <p className="mt-1 text-right text-xs text-[#526d65]">{draft.message.length}/1000</p>

      <div className="mt-5 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-3">
        <label htmlFor="offer-delivery-value" className="text-sm font-semibold">
          Delivery estimate
          <input
            id="offer-delivery-value"
            type="number"
            min={1}
            step={1}
            value={draft.deliveryValue}
            onChange={(event) => update('deliveryValue', event.target.value)}
            className={fieldClass}
          />
        </label>
        <label htmlFor="offer-delivery-unit" className="text-sm font-semibold">
          Unit
          <select
            id="offer-delivery-unit"
            value={draft.deliveryUnit ?? ''}
            onChange={(event) => update('deliveryUnit', (event.target.value || null) as OfferRequest['delivery_unit'])}
            className={fieldClass}
          >
            <option value="">Choose</option>
            <option value="hours">Hours</option>
            <option value="days">Days</option>
            <option value="weeks">Weeks</option>
            <option value="months">Months</option>
          </select>
        </label>
      </div>

      {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      <button type="submit" disabled={sending} className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-[#2bad80] px-4 text-sm font-semibold text-[#032f26] hover:bg-[#239f76] disabled:cursor-not-allowed disabled:opacity-60">
        {sending ? 'Sending application…' : 'Send application'}
      </button>
      <p className="mt-3 text-center text-xs leading-relaxed text-[#526d65]">Your message and delivery estimate will be shared with the client.</p>
    </form>
  )
}

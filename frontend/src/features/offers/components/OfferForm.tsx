import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { submitOffer } from '../api'
import { toOfferRequest } from '../service'
import type { OfferDraft, OfferRequest } from '../types'

type OfferFormProps = {
  jobId: string
  budgetTaka: number
  onSubmitted: () => void
}

const fieldClass =
  'mt-2 block h-11 w-full rounded-xl border border-[#d7e2de] bg-white px-3 text-sm focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]'

const initialDraft: OfferDraft = { message: '', bid: '', deliveryValue: '', deliveryUnit: null }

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
    if (request.bid_taka !== null && request.bid_taka > budgetTaka) {
      setError(`Your offer cannot be higher than the task budget of ৳${budgetTaka.toLocaleString('en-BD')}.`)
      return
    }

    setSending(true)
    try {
      await submitOffer(jobId, request)
      setSubmitted(true)
      onSubmitted()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to send your offer.')
    } finally {
      setSending(false)
    }
  }

  if (submitted) {
    return (
      <div role="status" className="mt-7 rounded-2xl bg-[#e6f6f1] p-5">
        <h3 className="font-semibold text-[#063830]">Offer sent</h3>
        <p className="mt-1 text-sm text-[#435f57]">You can follow the client’s response in your offers.</p>
        <Link to="/offers" className="mt-3 inline-block text-sm font-semibold text-[#12684f] underline underline-offset-2">View my offers</Link>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="mt-7 border-t border-[#d7e2de] pt-6">
      <h3 className="text-lg font-semibold">Send an offer</h3>
      <p className="mt-1 text-sm text-[#526d65]">Introduce yourself and explain how you’d handle this task. Your price cannot exceed the budget.</p>

      <label htmlFor="offer-message" className="mt-5 block text-sm font-semibold">Message</label>
      <textarea
        id="offer-message"
        required
        maxLength={1000}
        rows={5}
        value={draft.message}
        onChange={(event) => update('message', event.target.value)}
        placeholder="Tell the client how you’ll approach this work."
        className="mt-2 block w-full resize-y rounded-xl border border-[#d7e2de] bg-white px-3.5 py-3 text-sm leading-relaxed focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]"
      />
      <p className="mt-1 text-right text-xs text-[#526d65]">{draft.message.length}/1000</p>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <label htmlFor="offer-bid" className="text-sm font-semibold">
          Your price (৳)
          <input
            id="offer-bid"
            type="number"
            min={1}
            max={budgetTaka}
            step={1}
            value={draft.bid}
            onChange={(event) => update('bid', event.target.value)}
            placeholder={`Up to ${budgetTaka}`}
            className={fieldClass}
          />
          <span className="mt-1 block text-xs font-normal text-[#526d65]">Leave blank to offer the full task budget.</span>
        </label>
        <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-3">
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
      </div>

      {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      <button type="submit" disabled={sending} className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-[#2bad80] px-4 text-sm font-semibold text-[#032f26] hover:bg-[#239f76] disabled:cursor-not-allowed disabled:opacity-60">
        {sending ? 'Sending offer…' : 'Send offer'}
      </button>
    </form>
  )
}

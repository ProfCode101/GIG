import type { FormEvent } from 'react'
import { TextField } from '../../../shared/components/TextField'
import type { AnalyzedCard, ConfirmNidRequest } from '../types'
import { verificationButton } from './VerificationFrame'

type NationalIdDetailsFormProps = {
  card: AnalyzedCard
  busy: boolean
  error: string
  onConfirm: (details: ConfirmNidRequest) => void
}

export function NationalIdDetailsForm({ card, busy, error, onConfirm }: NationalIdDetailsFormProps) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const value = (name: string) => String(fields.get(name) ?? '').trim()

    onConfirm({
      submission_id: card.submission_id,
      nid_number: value('nid_number'),
      full_name: value('full_name'),
      father_name: value('father_name') || null,
      mother_name: value('mother_name') || null,
      date_of_birth: value('date_of_birth'),
    })
  }

  return (
    <form onSubmit={handleSubmit} className="mt-5">
      <fieldset disabled={busy} className="grid gap-4 rounded-xl border border-[#d7e2de] bg-[#f2f6f5] p-4 sm:grid-cols-2 sm:p-5">
        <legend className="px-1 font-semibold">Information from your NID</legend>
        <TextField id="nid-full-name" name="full_name" label="Full name" defaultValue={card.full_name ?? ''} maxLength={150} required />
        <TextField id="nid-number" name="nid_number" label="NID number" inputMode="numeric" defaultValue={card.nid_number} maxLength={30} hint="Use the 10-, 13-, or 17-digit number on your card." required />
        <TextField id="nid-father-name" name="father_name" label="Father’s name (optional)" defaultValue={card.father_name ?? ''} maxLength={150} />
        <TextField id="nid-mother-name" name="mother_name" label="Mother’s name (optional)" defaultValue={card.mother_name ?? ''} maxLength={150} />
        <TextField id="nid-birth-date" name="date_of_birth" label="Date of birth" type="date" defaultValue={card.date_of_birth ?? ''} required />
      </fieldset>

      {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
      <p className="mt-5 text-center text-xs text-[#526d65]">Confirm that these details match your card to continue.</p>
      <button type="submit" disabled={busy} className={`mt-2 w-full ${verificationButton}`}>
        <span aria-hidden="true">→</span> {busy ? 'Saving details…' : 'Confirm & continue to face check'}
      </button>
    </form>
  )
}

import { Link, useNavigate } from 'react-router'
import { confirmNid } from '../api'
import { IdDocumentIcon } from '../components/IdDocumentIcon'
import { NationalIdDetailsForm } from '../components/NationalIdDetailsForm'
import { VerificationFrame } from '../components/VerificationFrame'
import { useNationalIdDraft, useVerificationRequest } from '../hooks'
import type { ConfirmNidRequest } from '../types'

const uploadPath = '/verification/national-id?replace=1'

export function NationalIdReviewPage() {
  const { card, draft, setCard, updateDraft } = useNationalIdDraft()
  const { busy, error, run } = useVerificationRequest()
  const navigate = useNavigate()

  function handleConfirm(details: ConfirmNidRequest) {
    if (!card) return

    void run(async (signal) => {
      await confirmNid(details, signal)
      if (signal.aborted) return
      setCard({ ...card, ...details })
      navigate('/verification/face-check')
    })
  }

  return (
    <VerificationFrame step={2} title="Review your NID details">
      {card ? (
        <>
          <p className="mt-2 text-sm text-[#526d65]">Check the scanned details and correct any errors before continuing.</p>
          {draft.front && (
            <div className="mt-5 flex items-center gap-3 rounded-xl bg-[#e6f6f1] p-4">
              <IdDocumentIcon selected />
              <div className="min-w-0">
                <p className="text-sm font-semibold">Front of national ID</p>
                <p className="mt-1 text-xs break-all text-[#526d65]">{draft.front.name}</p>
              </div>
            </div>
          )}
          <NationalIdDetailsForm key={card.submission_id} card={card} busy={busy} error={error} onConfirm={handleConfirm} />
        </>
      ) : (
        <p className="mt-3 text-sm text-[#526d65]">Upload and analyze your national ID before reviewing the details.</p>
      )}
      <div className="mt-6 text-center">
        <Link to={uploadPath} onClick={() => updateDraft({ front: null })} className="text-sm font-semibold hover:underline">
          {card ? 'Upload a different image' : 'Back to upload'}
        </Link>
      </div>
    </VerificationFrame>
  )
}

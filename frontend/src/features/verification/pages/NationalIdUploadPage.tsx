import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { ApiError } from '../../../shared/api/apiClient'
import { analyzeNationalId } from '../api'
import { IdFileInput } from '../components/IdFileInput'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'
import { useNationalIdDraft, useVerificationRequest } from '../hooks'

export function NationalIdUploadPage() {
  const { draft, updateDraft, setCard } = useNationalIdDraft()
  const navigate = useNavigate()
  const { busy, error, run } = useVerificationRequest()

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const image = draft.front
    if (!image) return

    void run(async (signal) => {
      try {
        const result = await analyzeNationalId(image, signal)
        if (signal.aborted) return
        setCard(result)
        navigate('/verification/national-id/review')
      } catch (cause) {
        if (!signal.aborted && cause instanceof ApiError && cause.status === 422) {
          navigate('/verification/status')
          return
        }
        throw cause
      }
    })
  }

  return (
    <VerificationFrame step={2} title="A real ID. A real you.">
      <p className="mt-2 text-sm text-[#526d65]">
        Choose the front of your national identity card with the portrait and all four corners visible.
      </p>
      <form className="mt-5" onSubmit={handleSubmit}>
        <fieldset disabled={busy} className="grid gap-5 sm:grid-cols-2 sm:gap-x-6">
          <IdFileInput side="Front" file={draft.front} onSelect={(front) => updateDraft({ front })} />
          <IdFileInput side="Back" file={draft.back} onSelect={(back) => updateDraft({ back })} />
        </fieldset>
        <p className="mt-2 text-xs text-[#526d65]">The back is optional and stays in this tab. The API analyzes the front image.</p>

        <h3 className="mt-5 text-sm font-semibold">For a smooth verification</h3>
        <ul className="mt-4 space-y-4 text-xs text-[#526d65]">
          {['Use an original, unexpired government-issued ID.', 'Keep details sharp, without glare or cropped edges.'].map((tip) => (
            <li key={tip} className="flex items-center gap-3">
              <span aria-hidden="true" className="grid size-4 shrink-0 place-items-center rounded-sm bg-[#063830] text-white">✓</span>
              {tip}
            </li>
          ))}
        </ul>
        {error && <p role="alert" className="mt-4 text-sm text-red-700">{error} <Link to="/auth" className="underline">Sign in</Link></p>}
        <button type="submit" disabled={!draft.front || busy} className={`mt-5 w-full ${verificationButton}`}>
          <span aria-hidden="true">→</span> {busy ? 'Analyzing ID…' : 'Continue to review'}
        </button>
      </form>
      <div className="mt-8 text-center">
        <Link to="/verification" className="text-sm font-semibold hover:underline">Back</Link>
      </div>
      <p className="mt-8 text-xs text-[#526d65]">The front image is sent for OCR and portrait comparison.</p>
    </VerificationFrame>
  )
}

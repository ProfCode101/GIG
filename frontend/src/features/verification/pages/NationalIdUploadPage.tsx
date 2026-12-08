import { Link, useNavigate } from 'react-router'
import { IdFileInput } from '../components/IdFileInput'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'
import { useNationalIdDraft } from '../hooks'

const fieldClass = 'mt-2 block h-[50px] w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 text-sm font-normal focus-visible:outline-2 focus-visible:outline-[#239f76]'

export function NationalIdUploadPage() {
  const { draft, updateDraft } = useNationalIdDraft()
  const navigate = useNavigate()

  return (
    <VerificationFrame step={2} title="A real ID. A real you.">
      <p className="mt-2 text-sm text-[#526d65]">
        Select both sides of your national identity card. All four corners should be visible.
      </p>
      <form className="mt-5" onSubmit={(event) => {
        event.preventDefault()
        if (draft.front && draft.back && draft.name.trim()) navigate('/verification/national-id/review')
      }}>
        <div className="grid gap-5 sm:grid-cols-2 sm:gap-x-6">
          <label className="text-sm font-semibold">
            Issuing country
            <select className={fieldClass} value={draft.country} onChange={(event) => updateDraft({ country: event.target.value })}>
              <option>Bangladesh</option>
              <option>United States</option>
              <option>United Kingdom</option>
              <option>Other</option>
            </select>
          </label>
          <label className="text-sm font-semibold">
            Name on ID
            <input required className={fieldClass} value={draft.name} onChange={(event) => updateDraft({ name: event.target.value })} />
          </label>
          <IdFileInput side="Front" file={draft.front} onSelect={(front) => updateDraft({ front })} />
          <IdFileInput side="Back" file={draft.back} onSelect={(back) => updateDraft({ back })} />
        </div>

        <h3 className="mt-5 text-sm font-semibold">For a smooth verification</h3>
        <ul className="mt-4 space-y-4 text-xs text-[#526d65]">
          {['Use an original, unexpired government-issued ID.', 'Keep details sharp, without glare or cropped edges.'].map((tip) => (
            <li key={tip} className="flex items-center gap-3">
              <span aria-hidden="true" className="grid size-4 shrink-0 place-items-center rounded-sm bg-[#063830] text-white">✓</span>
              {tip}
            </li>
          ))}
        </ul>
        <button type="submit" disabled={!draft.front || !draft.back || !draft.name.trim()} className={`mt-5 w-full ${verificationButton}`}>
          <span aria-hidden="true">→</span> Continue to review
        </button>
      </form>
      <div className="mt-8 text-center">
        <Link to="/verification" className="text-sm font-semibold hover:underline">Back</Link>
      </div>
      <p className="mt-8 text-xs text-[#526d65]">Demo mode · Files stay in this browser tab.</p>
    </VerificationFrame>
  )
}

import { Link } from 'react-router'
import { IdDocumentIcon } from '../components/IdDocumentIcon'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'
import { useNationalIdDraft } from '../hooks'

const uploadPath = '/verification/national-id'

export function NationalIdReviewPage() {
  const { draft, updateDraft } = useNationalIdDraft()
  const ready = Boolean(draft.front && draft.back && draft.name.trim())

  const details = [
    ['Name', draft.name],
    ['Father’s name', 'James Morgan'],
    ['Mother’s name', 'Sarah Morgan'],
    ['Date of birth', '15 March 1994'],
    ['NID no.', '1234 5678 90'],
  ]

  return (
    <VerificationFrame step={2} title="Review your NID details">
      {ready ? (
        <>
          <p className="mt-2 text-sm text-[#526d65]">Check the name you entered and preview how scanned NID details would appear.</p>
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            {[
              ['Front of national ID', draft.front?.name],
              ['Back of national ID', draft.back?.name],
            ].map(([label, filename]) => (
              <div key={label} className="flex min-w-0 items-center gap-3 rounded-xl bg-[#e6f6f1] p-4">
                <IdDocumentIcon selected />
                <div className="min-w-0">
                  <p className="text-sm font-semibold">{label}</p>
                  <p className="mt-1 text-xs break-all text-[#526d65]">✓ {filename}</p>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold">Information from your NID</h3>
            <span className="rounded-full bg-[#f2f6f5] px-2.5 py-1.5 text-xs font-semibold">Demo details</span>
          </div>
          <dl className="mt-3 overflow-hidden rounded-xl border border-[#d7e2de]">
            {details.map(([label, value]) => (
              <div key={label} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-center gap-2 px-4 py-4 odd:bg-[#f2f6f5] sm:grid-cols-[minmax(0,2fr)_minmax(0,5fr)] sm:px-5">
                <dt className="text-sm text-[#526d65]">{label}</dt>
                <dd className="text-sm font-semibold break-words">{value}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-xl bg-[#f2f6f5] p-4">
            <div>
              <p className="text-sm font-semibold">Something doesn’t look right?</p>
              <p className="mt-1 text-xs text-[#526d65]">Choose clearer images with all four corners visible.</p>
            </div>
            <Link
              to={uploadPath}
              onClick={() => updateDraft({ front: null, back: null })}
              className="inline-flex items-center gap-2 rounded-xl border border-[#d7e2de] bg-white px-4 py-3 text-sm font-semibold hover:bg-[#e6f6f1]"
            >
              <IdDocumentIcon /> Reupload images
            </Link>
          </div>
          <p className="mt-5 text-center text-xs text-[#526d65]">The name comes from your form. The remaining details are samples.</p>
          <Link to="/verification/face-check" className={`mt-2 w-full ${verificationButton}`}>
            <span aria-hidden="true">→</span> Confirm &amp; continue to face check
          </Link>
        </>
      ) : (
        <p className="mt-3 text-sm text-[#526d65]">Select both sides of your national ID before reviewing the details.</p>
      )}
      <div className="mt-6 text-center">
        <Link to={uploadPath} className="text-sm font-semibold hover:underline">Back to upload</Link>
      </div>
      <p className="mt-8 text-xs text-[#526d65]">Demo mode · Documents stay in this browser tab.</p>
    </VerificationFrame>
  )
}

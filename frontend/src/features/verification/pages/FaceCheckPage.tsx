import { Link } from 'react-router'
import { FaceCheckPreview } from '../components/FaceCheckPreview'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'

const prompts = ['Look straight', 'Turn slightly', 'Blink once']

export function FaceCheckPage() {
  return (
    <VerificationFrame step={3} title="One last friendly face check.">
      <p className="mt-2 text-sm text-[#526d65]">
        A short live check helps us match you to your documents. It takes about 30 seconds.
      </p>

      <FaceCheckPreview />

      <ol className="mt-5 grid grid-cols-3 gap-3 text-xs" aria-label="Face check instructions">
        {prompts.map((prompt, index) => (
          <li key={prompt}>
            <span className={`inline-flex rounded-full px-2.5 py-1 font-semibold ${index === 0 ? 'bg-[#baf3e9]' : 'bg-[#f2f6f5]'}`}>
              0{index + 1}
            </span>
            <p className="mt-1">{prompt}</p>
          </li>
        ))}
      </ol>

      <p className="mt-5 flex items-center gap-3 text-xs text-[#526d65]">
        <span aria-hidden="true" className="grid size-4 shrink-0 place-items-center rounded-sm bg-[#063830] text-white">✓</span>
        Remove sunglasses. Use good lighting. Keep your face visible.
      </p>

      <Link to="/verification/status" aria-describedby="face-check-preview-note" className={`mt-5 w-full ${verificationButton}`}>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="size-4">
          <path d="M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3m-8 0H5a2 2 0 0 1-2-2v-3m6-7h.01m6 0h.01m-5 6a3 3 0 0 0 4 0" />
        </svg>
        Start liveness check
      </Link>

      <div className="mt-8 text-center">
        <Link to="/verification/national-id/review" className="text-sm font-semibold hover:underline">Back</Link>
      </div>
      <p id="face-check-preview-note" className="mt-8 text-xs text-[#526d65]">Demo mode · This continues to the review status without using the camera.</p>
    </VerificationFrame>
  )
}

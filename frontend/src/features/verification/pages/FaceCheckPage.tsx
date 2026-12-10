import { Link, useNavigate } from 'react-router'
import { submitFaceCheck } from '../api'
import { FaceCheckPreview } from '../components/FaceCheckPreview'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'
import { useFaceCheckCamera, useFaceLandmarker, useFaceMovement, useNationalIdDraft, useVerificationRequest } from '../hooks'

const prompts = [
  { phase: 'straight', title: 'Look straight', instruction: 'Face the camera and hold still.' },
  { phase: 'move', title: 'Move your head', instruction: 'Slowly turn to either side or tilt up or down, then hold briefly.' },
] as const

export function FaceCheckPage() {
  const { card, progress } = useNationalIdDraft()
  const submissionId = progress?.status.submission_id
  if (!submissionId || !progress?.status.nid_confirmed) {
    return (
      <VerificationFrame step={3} title="One last friendly face check.">
        <p className="mt-3 text-sm text-[#526d65]">Upload and confirm your national ID before starting a face check.</p>
        <Link to="/verification/national-id" className={`mt-5 w-full ${verificationButton}`}>Go to ID upload</Link>
      </VerificationFrame>
    )
  }

  return <FaceCheck submissionId={submissionId} hasReview={Boolean(card)} />
}

function FaceCheck({ submissionId, hasReview }: { submissionId: string; hasReview: boolean }) {
  const navigate = useNavigate()
  const { busy, error, run } = useVerificationRequest()
  const camera = useFaceCheckCamera()
  const { landmarkerRef, status: modelStatus } = useFaceLandmarker(camera.status === 'on')
  const modelReady = modelStatus === 'ready'
  const { phase, bounds, trackingError, startCheck, photoRef } = useFaceMovement(camera.videoRef, landmarkerRef, modelReady)
  const checking = phase === 'straight' || phase === 'move'
  const completed = phase === 'complete'

  function handleNext() {
    if (!completed) return

    void run(async (signal) => {
      const photo = await photoRef.current
      if (signal.aborted) return
      if (!photo) throw new Error('No straight-on image was captured. Retake the movement check.')
      await submitFaceCheck(submissionId, photo, true, signal)
      if (!signal.aborted) navigate('/verification/status')
    })
  }

  return (
    <VerificationFrame step={3} title="One last friendly face check.">
      <p className="mt-2 text-sm text-[#526d65]">
        Line up your face in the camera preview, then start the two-step liveness check.
      </p>

      <FaceCheckPreview camera={camera} modelStatus={modelStatus} bounds={bounds} />

      <ol className="mt-5 grid gap-3 sm:grid-cols-2" aria-label="Liveness check steps">
        {prompts.map(({ phase: step, title, instruction }, index) => {
          const active = phase === step
          const done = completed || (phase === 'move' && step === 'straight')

          return (
            <li
              key={step}
              aria-current={active ? 'step' : undefined}
              className={`rounded-xl border p-3 ${active ? 'border-[#239f76] bg-[#e6f6f1]' : 'border-[#d7e2de]'}`}
            >
              <div className="flex items-center gap-2 text-sm font-semibold">
                <span className={`grid size-7 shrink-0 place-items-center rounded-full text-xs ${active || done ? 'bg-[#baf3e9]' : 'bg-[#f2f6f5]'}`} aria-hidden="true">
                  {done ? '✓' : index + 1}
                </span>
                {title}
                {done && <span className="text-xs text-[#12684f]">Done</span>}
              </div>
              <p className="mt-1 text-xs text-[#526d65]">{instruction}</p>
            </li>
          )
        })}
      </ol>

      {completed && <p role="status" className="mt-4 rounded-xl bg-[#e6f6f1] p-3 text-sm font-semibold">Success! Both movement checks are complete.</p>}
      {checking && modelReady && !bounds && <p role="status" className="mt-4 text-sm text-[#526d65]">Move back into the camera view to continue.</p>}
      {trackingError && <p role="alert" className="mt-4 text-sm text-red-700">Face tracking stopped. Start the check again to retry.</p>}

      <p className="mt-5 flex items-center gap-3 text-xs text-[#526d65]">
        <span aria-hidden="true" className="grid size-4 shrink-0 place-items-center rounded-sm bg-[#063830] text-white">✓</span>
        Remove sunglasses. Use good lighting. Keep your face visible.
      </p>

      {completed ? (
        <button type="button" disabled={busy} onClick={handleNext} className={`mt-5 w-full ${verificationButton}`}>
          {busy ? 'Submitting…' : 'Next'}
        </button>
      ) : (
        <button
          type="button"
          disabled={!modelReady || checking}
          onClick={startCheck}
          className={`mt-5 w-full ${verificationButton}`}
        >
          {checking ? 'Liveness check in progress' : 'Start liveness check'}
        </button>
      )}

      {error && (
        <div className="mt-4 text-sm">
          <p role="alert" className="text-red-700">{error}</p>
          <div className="mt-2 flex flex-wrap gap-4">
            <button type="button" disabled={!modelReady || busy} onClick={startCheck} className="underline">Retake face check</button>
            <Link to="/verification/national-id?replace=1" className="underline">Replace national ID</Link>
            <Link to="/auth" className="underline">Sign in</Link>
          </div>
        </div>
      )}
      <div className="mt-8 text-center">
        <Link to={hasReview ? '/verification/national-id/review' : '/verification/national-id?replace=1'} className="text-sm font-semibold hover:underline">
          {hasReview ? 'Back' : 'Replace national ID'}
        </Link>
      </div>
      <p className="mt-8 text-xs text-[#526d65]">Live video stays on this device. Next sends one straight-on photo for comparison with your ID.</p>
    </VerificationFrame>
  )
}

import type { useFaceCheckCamera, useFaceLandmarker } from '../hooks'
import type { FaceBounds } from '../types'

type FaceCheckPreviewProps = {
  camera: ReturnType<typeof useFaceCheckCamera>
  modelStatus: ReturnType<typeof useFaceLandmarker>['status']
  bounds: FaceBounds | null
}

export function FaceCheckPreview({ camera, modelStatus, bounds }: FaceCheckPreviewProps) {
  const { videoRef, status, error, startCamera, stopCamera } = camera

  return (
    <div className="mt-5">
      <figure className="relative grid h-[clamp(15rem,28vw,23.75rem)] place-items-center overflow-hidden rounded-2xl bg-[#141817] px-4 pt-8 pb-14">
        <video
          ref={videoRef}
          aria-label="Live camera preview"
          autoPlay
          muted
          playsInline
          className={`absolute inset-0 h-full w-full -scale-x-100 object-cover ${status === 'on' ? '' : 'invisible'}`}
        />
        {bounds && (
          <svg
            aria-hidden="true"
            viewBox={`0 0 ${bounds.frameWidth} ${bounds.frameHeight}`}
            preserveAspectRatio="xMidYMid slice"
            className="pointer-events-none absolute inset-0 h-full w-full -scale-x-100"
          >
            <rect x={bounds.x} y={bounds.y} width={bounds.width} height={bounds.height} rx="8" fill="none" stroke="#35ccc2" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
        )}
        <span role="status" className="absolute top-4 left-4 inline-flex items-center gap-1.5 rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-none font-semibold uppercase">
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="size-3.5">
            <rect x="3" y="6" width="12" height="12" rx="2" />
            <path d="m15 10 6-3v10l-6-3" />
          </svg>
          {status === 'on' ? 'Camera on' : status === 'starting' ? 'Waiting for camera' : 'Camera off'}
        </span>
        {!bounds && <div aria-hidden="true" className="pointer-events-none relative aspect-[4/5] h-full max-h-[288px] rounded-[50%] border-2 border-[#35ccc2]" />}
        <figcaption className="absolute inset-x-4 bottom-4 rounded-xl bg-[#03332b] px-4 py-3 text-center text-xs text-white sm:text-sm">
          {status === 'on' && (bounds ? 'Face detected' : 'Position your face inside the oval')}
          {status === 'starting' && 'Allow camera access when your browser asks'}
          {status === 'off' && 'Enable your camera to see a live preview'}
        </figcaption>
      </figure>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={status === 'off' ? startCamera : stopCamera}
          className="min-h-10 cursor-pointer rounded-lg border border-[#d7e2de] px-3 text-sm font-semibold hover:bg-[#e6f6f1]"
        >
          {status === 'off' ? 'Enable camera' : status === 'starting' ? 'Cancel camera request' : 'Turn off camera'}
        </button>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      </div>
      <div role="status" className="mt-2 text-xs text-[#526d65]">
        {modelStatus === 'loading' && 'Loading face tracking model…'}
        {modelStatus === 'ready' && 'Face tracking model loaded.'}
        {modelStatus === 'error' && 'Face tracking could not load. Turn the camera off and on to retry.'}
      </div>
    </div>
  )
}

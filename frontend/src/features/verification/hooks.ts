import type { FaceLandmarker } from '@mediapipe/tasks-vision'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useOutletContext } from 'react-router'
import { captureStraightFace, getFaceBounds, getFacePose, hasMovedHead, isLookingStraight } from './faceMovement'
import type { AnalyzedCard, FaceBounds, FaceCheckPhase, FacePose, NationalIdDraft, VerificationStatusResponse } from './types'
import { sendEmailVerificationCode, verifyEmailCode } from '../auth'


function wrongCodeMessage(attemptsLeft: number | null) {
  if (attemptsLeft === null) return 'That code is incorrect or no longer active. Check the email or request a new code.'
  if (attemptsLeft === 1) return 'That code didn’t match. You have 1 attempt left before you’ll need a new code.'
  return `That code didn’t match. Check the code and try again. ${attemptsLeft} attempts left.`
}

export function useEmailVerification() {
  const [sentTo, setSentTo] = useState('')
  const [code, setCode] = useState('')
  const [secondsLeft, setSecondsLeft] = useState(0)
  const [verified, setVerified] = useState(false)
  const [error, setError] = useState('')
  const [sendError, setSendError] = useState('')
  const [busy, setBusy] = useState(false)
  /** The current code can no longer be used (expired or locked); only a new code helps. */
  const [needsNewCode, setNeedsNewCode] = useState(false)
  const coolingDown = secondsLeft > 0

  useEffect(() => {
    if (!coolingDown) return

    const timer = window.setInterval(() => {
      setSecondsLeft((seconds) => Math.max(0, seconds - 1))
    }, 1000)

    return () => window.clearInterval(timer)
  }, [coolingDown])

  async function sendCode(email: string) {
    setBusy(true)
    setSendError('')
    const result = await sendEmailVerificationCode(email)
    setBusy(false)

    if (result.status === 'sent') {
      setSentTo(email)
      setCode('')
      setError('')
      setNeedsNewCode(false)
      setSecondsLeft(result.resendAfterSeconds)
      return
    }

    if (result.status === 'rate_limited' && result.retryAfterSeconds) {
      setSecondsLeft(result.retryAfterSeconds)
    }
    setSendError(result.message)
  }

  function changeCode(value: string) {
    setCode(value.replace(/[^0-9]/g, '').slice(0, 6))
    setError('')
  }

  async function verifyCode() {
    setBusy(true)
    const result = await verifyEmailCode(sentTo, code)
    setBusy(false)

    if (result.status === 'verified') {
      setVerified(true)
    } else if (result.status === 'expired') {
      setNeedsNewCode(true)
      setError('This code has expired. Request a new code to continue.')
    } else if (result.status === 'too_many_attempts') {
      setNeedsNewCode(true)
      setError('Too many incorrect attempts, so this code is locked. Request a new code to continue.')
    } else if (result.status === 'invalid') {
      setError(wrongCodeMessage(result.attemptsLeft))
    } else {
      setError(result.message)
    }
  }

  return {
    sentTo,
    code,
    secondsLeft,
    verified,
    error,
    sendError,
    busy,
    needsNewCode,
    sendCode,
    changeCode,
    verifyCode,
  }
}

export function useNationalIdDraft() {
  return useOutletContext<{
    draft: NationalIdDraft
    card: AnalyzedCard | null
    progress: { email: string | null; status: VerificationStatusResponse } | null
    setCard: (card: AnalyzedCard) => void
    updateDraft: (change: Partial<NationalIdDraft>) => void
  }>()
}

export function useFaceCheckCamera() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const captureRef = useRef<AbortController | null>(null)
  const [status, setStatus] = useState<'off' | 'starting' | 'on'>('off')
  const [error, setError] = useState('')

  const stopCamera = useCallback(() => {
    captureRef.current?.abort()
    captureRef.current = null
    setStatus('off')
    setError('')
  }, [])

  const startCamera = useCallback(async () => {
    if (captureRef.current) return

    const video = videoRef.current
    if (!video || !navigator.mediaDevices?.getUserMedia) {
      setError('Camera access requires a supported browser on HTTPS or localhost.')
      return
    }

    const capture = new AbortController()
    captureRef.current = capture
    setStatus('starting')
    setError('')

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'user' } },
        audio: false,
      })
      const tracks = stream.getTracks()

      const releaseStream = () => {
        for (const track of tracks) {
          track.removeEventListener('ended', handleCameraEnded)
          track.stop()
        }
        if (video.srcObject === stream) video.srcObject = null
      }

      function handleCameraEnded() {
        stopCamera()
        setError('The camera disconnected. Reconnect it and try again.')
      }

      if (capture.signal.aborted) {
        releaseStream()
        return
      }

      capture.signal.addEventListener('abort', releaseStream, { once: true })
      for (const track of tracks) {
        track.addEventListener('ended', handleCameraEnded)
      }

      video.srcObject = stream
      await video.play()
      if (!capture.signal.aborted) setStatus('on')
    } catch (cause) {
      if (capture.signal.aborted) return

      stopCamera()
      const name = cause instanceof DOMException ? cause.name : ''
      if (name === 'NotAllowedError') {
        setError('Allow camera access in your browser settings, then try again.')
      } else if (name === 'NotFoundError') {
        setError('No camera was found. Connect a camera and try again.')
      } else {
        setError('The camera could not start. Close other apps using it and try again.')
      }
    }
  }, [stopCamera])

  useEffect(() => {
    // Let Strict Mode's initial setup and cleanup finish before requesting permission.
    const timer = window.setTimeout(startCamera, 0)

    return () => {
      window.clearTimeout(timer)
      captureRef.current?.abort()
      captureRef.current = null
    }
  }, [startCamera])

  return { videoRef, status, error, startCamera, stopCamera }
}

export function useFaceLandmarker(cameraReady: boolean) {
  const landmarkerRef = useRef<FaceLandmarker | null>(null)
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')

  useEffect(() => {
    if (!cameraReady) return

    let cancelled = false

    async function load() {
      setStatus('loading')

      try {
        const { createFaceLandmarker } = await import('./faceLandmarker')
        if (cancelled) return

        const landmarker = await createFaceLandmarker()
        if (cancelled) {
          landmarker.close()
          return
        }

        landmarkerRef.current = landmarker
        setStatus('ready')
      } catch {
        if (!cancelled) setStatus('error')
      }
    }

    void load()

    return () => {
      cancelled = true
      landmarkerRef.current?.close()
      landmarkerRef.current = null
    }
  }, [cameraReady])

  return { landmarkerRef, status: cameraReady ? status : 'idle' }
}

export function useFaceMovement(
  videoRef: React.RefObject<HTMLVideoElement | null>,
  landmarkerRef: React.RefObject<FaceLandmarker | null>,
  modelReady: boolean,
) {
  const [phase, setPhase] = useState<FaceCheckPhase>('idle')
  const [bounds, setBounds] = useState<FaceBounds | null>(null)
  const [trackingError, setTrackingError] = useState(false)
  const baselineRef = useRef<FacePose | null>(null)
  const photoRef = useRef<Promise<Blob | null> | null>(null)

  function startCheck() {
    baselineRef.current = null
    photoRef.current = null
    setTrackingError(false)
    setPhase('straight')
  }

  useEffect(() => {
    const video = videoRef.current
    const landmarker = landmarkerRef.current
    if (!modelReady || trackingError || !video || !landmarker) return

    let frameId = 0
    let lastVideoTime = -1
    let lastSample = -Infinity
    let stableSince: number | null = null

    function checkPose(matrix: number[] | undefined, now: number) {
      if (!video || !matrix || (phase !== 'straight' && phase !== 'move')) {
        stableSince = null
        return
      }

      const pose = getFacePose(matrix)
      const baseline = baselineRef.current
      const matches = phase === 'straight' ? isLookingStraight(pose) : baseline && hasMovedHead(pose, baseline)
      if (!matches) {
        stableSince = null
        return
      }

      stableSince ??= now
      if (now - stableSince < 300) return

      if (phase === 'straight') {
        photoRef.current = captureStraightFace(video)
        baselineRef.current = pose
        setPhase('move')
      } else {
        setPhase('complete')
      }
    }

    function tick(now: number) {
      if (!video || !landmarker) return
      if (video.readyState >= 2 && video.currentTime !== lastVideoTime && now - lastSample >= 50) {
        if (now - lastSample > 250) stableSince = null
        lastSample = now
        lastVideoTime = video.currentTime

        try {
          const result = landmarker.detectForVideo(video, now)
          const landmarks = result.faceLandmarks[0]
          setBounds(landmarks?.length ? getFaceBounds(landmarks, video.videoWidth, video.videoHeight) : null)
          checkPose(landmarks?.length ? result.facialTransformationMatrixes[0]?.data : undefined, now)
        } catch {
          setBounds(null)
          setTrackingError(true)
          setPhase('idle')
          return
        }
      }

      frameId = requestAnimationFrame(tick)
    }

    frameId = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frameId)
  }, [landmarkerRef, modelReady, phase, trackingError, videoRef])

  return { phase, bounds: modelReady ? bounds : null, trackingError, startCheck, photoRef }
}

export function useVerificationRequest() {
  const requestRef = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => () => requestRef.current?.abort(), [])

  async function run(operation: (signal: AbortSignal) => Promise<void>) {
    if (requestRef.current) return

    const request = new AbortController()
    requestRef.current = request
    setBusy(true)
    setError('')
    try {
      await operation(request.signal)
    } catch (cause) {
      if (!request.signal.aborted) setError(cause instanceof Error ? cause.message : 'Verification request failed.')
    } finally {
      requestRef.current = null
      if (!request.signal.aborted) setBusy(false)
    }
  }

  return { busy, error, run }
}

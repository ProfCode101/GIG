import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router'
import { sendEmailVerificationCode, verifyEmailCode } from './api'
import type { NationalIdDraft } from './types'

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
    updateDraft: (change: Partial<NationalIdDraft>) => void
  }>()
}

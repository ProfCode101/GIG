import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router'
import type { NationalIdDraft } from './types'

export const demoVerificationCode = '482916'

export function useEmailVerification() {
  const [sentTo, setSentTo] = useState('')
  const [code, setCode] = useState('')
  const [secondsLeft, setSecondsLeft] = useState(0)
  const [verified, setVerified] = useState(false)
  const [error, setError] = useState('')
  const coolingDown = secondsLeft > 0

  useEffect(() => {
    if (!coolingDown) return

    const timer = window.setInterval(() => {
      setSecondsLeft((seconds) => Math.max(0, seconds - 1))
    }, 1000)

    return () => window.clearInterval(timer)
  }, [coolingDown])

  function sendCode(email: string) {
    setSentTo(email)
    setCode('')
    setError('')
    setSecondsLeft(30)
  }

  function changeCode(value: string) {
    setCode(value.replace(/[^0-9]/g, '').slice(0, 6))
    setError('')
  }

  function verifyCode() {
    if (code !== demoVerificationCode) {
      setError('That code didn’t match. Check the code and try again.')
      return
    }

    setVerified(true)
  }

  return { sentTo, code, secondsLeft, verified, error, sendCode, changeCode, verifyCode }
}

export function useNationalIdDraft() {
  return useOutletContext<{
    draft: NationalIdDraft
    updateDraft: (change: Partial<NationalIdDraft>) => void
  }>()
}

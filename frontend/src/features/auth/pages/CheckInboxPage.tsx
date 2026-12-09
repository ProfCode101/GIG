import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { requestPasswordReset, verifyResetCode } from '../api'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'
import { useCountdown, usePasswordResetFlow } from '../hooks'
import { resetPaths } from '../resetPaths'

function wrongCodeMessage(attemptsLeft: number | null) {
  if (attemptsLeft === null) return 'That code is incorrect or no longer active. Check the email or request a new code.'
  if (attemptsLeft === 1) {
    return 'That code is incorrect. You have 1 attempt left before you’ll need a new code.'
  }
  return `That code is incorrect. Check the email and try again. ${attemptsLeft} attempts left.`
}

export function CheckInboxPage() {
  const navigate = useNavigate()
  const { reset, updateReset } = usePasswordResetFlow()
  const { secondsLeft, display } = useCountdown(reset.codeExpiresAt)
  const { secondsLeft: resendSecondsLeft, display: resendDisplay } = useCountdown(reset.resendAvailableAt)
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const codeInputRef = useRef<HTMLInputElement>(null)
  const expired = reset.codeExpiresAt !== null && secondsLeft === 0

  useEffect(() => {
    if (expired) navigate(resetPaths.expired, { replace: true })
  }, [expired, navigate])

  if (!reset.email || !reset.codeExpiresAt) {
    return <Navigate to={resetPaths.request} replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    const result = await verifyResetCode(reset.email, code)
    setBusy(false)

    if (result.status === 'expired') {
      navigate(resetPaths.expired, { replace: true })
    } else if (result.status === 'too_many_attempts') {
      navigate(resetPaths.tooManyAttempts, { replace: true })
    } else if (result.status === 'invalid') {
      setError(wrongCodeMessage(result.attemptsLeft))
      setNotice('')
      codeInputRef.current?.select() // keep the code so a single typo is quick to fix
    } else if (result.status === 'error') {
      setError(result.message)
      setNotice('')
    } else {
      updateReset({ resetToken: result.resetToken })
      navigate(resetPaths.newPassword, { replace: true })
    }
  }

  async function handleResend() {
    setBusy(true)
    const result = await requestPasswordReset(reset.email)
    setBusy(false)

    if (result.status === 'sent') {
      const now = Date.now()
      updateReset({
        codeExpiresAt: now + result.expiresInSeconds * 1000,
        resendAvailableAt: now + result.resendAfterSeconds * 1000,
      })
      setCode('')
      setError('')
      setNotice(`A new code is on its way to ${reset.email}.`)
    } else if (result.status === 'not_found') {
      navigate(resetPaths.notFound, { replace: true })
    } else {
      setNotice('')
      setError(result.message)
    }
  }

  return (
    <AuthFrame
      title="Check your inbox"
      description={<>We sent a 6-digit reset code to <strong className="font-semibold text-[#063830]">{reset.email}</strong>.</>}
    >
      <form className="mt-6" onSubmit={handleSubmit}>
        <TextField
          ref={codeInputRef}
          id="reset-code"
          label="Enter 6-digit code"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          placeholder="••••••"
          maxLength={6}
          value={code}
          onChange={(event) => {
            setCode(event.target.value.replace(/[^0-9]/g, '').slice(0, 6))
            setError('')
          }}
          error={error}
          hint={<>Code expires in <span className="font-semibold tabular-nums">{display}</span>. Check your spam folder if you haven’t received an email.</>}
          inputClassName="tracking-[0.5em] tabular-nums"
          autoFocus
          required
        />
        <button type="submit" disabled={busy || code.length < 6} className={`mt-5 ${authButton}`}>
          <AuthIcon name="arrowUpRight" />
          {busy ? 'Checking…' : 'Verify code'}
        </button>
      </form>

      <div className="mt-6 flex flex-col items-start gap-4">
        {resendSecondsLeft > 0 ? (
          <p className="text-sm text-[#526d65]">
            Resend code in <span className="font-semibold tabular-nums">{resendDisplay}</span>
          </p>
        ) : (
          <button type="button" onClick={handleResend} disabled={busy} className={`${authTextLink} disabled:opacity-60`}>
            Resend reset code
          </button>
        )}
        {notice && <p role="status" className="text-xs text-[#526d65]">{notice}</p>}
        <p className="text-xs text-[#526d65]">
          Entered the wrong email?{' '}
          <Link to={resetPaths.request} className="font-semibold text-[#063830] hover:underline">
            Try another email
          </Link>
        </p>
        <Link to={resetPaths.login} className={authTextLink}>
          Back to sign in
        </Link>
      </div>
    </AuthFrame>
  )
}

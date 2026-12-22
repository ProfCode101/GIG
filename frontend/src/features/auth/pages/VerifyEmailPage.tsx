import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { sendEmailVerificationCode, verifyEmailCode } from '../api'
import { signInNewAccount } from '../newAccountHandoff' // [rabeya] continue to the ID check
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'
import { useCountdown } from '../hooks'
import type { EmailVerificationRouteState } from '../types'

export function VerifyEmailPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const state = location.state as EmailVerificationRouteState | null
  const [email, setEmail] = useState(state?.email ?? '')
  const [code, setCode] = useState('')
  const [codeSent, setCodeSent] = useState(state?.codeSent ?? false)
  const [notice, setNotice] = useState(state?.codeSent ? 'Check your email for the six-digit verification code.' : '')
  const [error, setError] = useState(state?.sendError ?? '')
  const [busy, setBusy] = useState<'sending' | 'verifying' | null>(null)
  const [verified, setVerified] = useState(false)
  const [needsNewCode, setNeedsNewCode] = useState(false)
  const [resendAvailableAt, setResendAvailableAt] = useState<number | null>(state?.resendAvailableAt ?? null)
  const cooldown = useCountdown(resendAvailableAt)

  async function handleSendCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || cooldown.secondsLeft) return

    setError('')
    setNotice('')
    setBusy('sending')
    const result = await sendEmailVerificationCode(email.trim())
    setBusy(null)

    if (result.status === 'sent') {
      setCodeSent(true)
      setCode('')
      setNeedsNewCode(false)
      setResendAvailableAt(Date.now() + result.resendAfterSeconds * 1000)
      setNotice('If this email belongs to an unverified account, a code has been sent.')
    } else {
      if (result.status === 'rate_limited' && result.retryAfterSeconds) {
        setResendAvailableAt(Date.now() + result.retryAfterSeconds * 1000)
      }
      setError(result.message)
    }
  }

  async function handleVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || needsNewCode || code.length !== 6) return

    setError('')
    setNotice('')
    setBusy('verifying')
    const result = await verifyEmailCode(email.trim(), code)
    setBusy(null)

    switch (result.status) {
      case 'verified':
        // [rabeya] registration goes on to the ID upload and face check, then to the admin
        if (await signInNewAccount(email.trim())) {
          navigate('/verification', { replace: true })
          return
        }
        setVerified(true)
        break
      case 'expired':
      case 'too_many_attempts':
        setNeedsNewCode(true)
        setError(result.status === 'expired'
          ? 'This code has expired. Request a new one.'
          : 'Too many attempts. Request a new code.')
        break
      case 'invalid':
        setError(result.attemptsLeft === null
          ? 'That code is incorrect or expired.'
          : `That code is incorrect. Attempts remaining: ${result.attemptsLeft}.`)
        break
      case 'error':
        setError(result.message)
    }
  }

  if (verified) {
    return (
      <AuthFrame
        title="Email verified"
        description="Your account is active and ready to use."
        icon={
          <span className="grid size-12 place-items-center rounded-full bg-[#e6f6f1] text-[#137a59]">
            <AuthIcon name="check" className="size-6" />
          </span>
        }
      >
        <Link to="/auth" className={`mt-7 ${authButton}`}>
          Sign in to your account
          <AuthIcon name="arrowUpRight" />
        </Link>
      </AuthFrame>
    )
  }

  return (
    <AuthFrame
      title="Verify your email"
      description="We’ll send a one-time code to confirm your email address."
    >
      <form className="mt-7" onSubmit={handleSendCode}>
        <TextField
          id="verify-email"
          label="Email address"
          type="email"
          autoComplete="email"
          autoCapitalize="none"
          placeholder="you@example.com"
          value={email}
          disabled={busy !== null}
          onChange={(event) => {
            setEmail(event.target.value)
            setResendAvailableAt(null)
            setNeedsNewCode(false)
            setError('')
            setCodeSent(false)
            setCode('')
            setNotice('')
          }}
          required
        />
        <button type="submit" disabled={busy !== null || cooldown.secondsLeft > 0} className={`mt-4 ${authButton}`}>
          <AuthIcon name="lock" />
          {busy === 'sending' ? 'Sending code…' : cooldown.secondsLeft > 0 ? `Resend in ${cooldown.display}` : codeSent ? 'Resend code' : 'Send verification code'}
        </button>
      </form>

      {codeSent && (
        <form className="mt-6 border-t border-[#d7e2de] pt-6" onSubmit={handleVerify}>
          <TextField
            id="verify-code"
            label="6-digit verification code"
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="000000"
            maxLength={6}
            pattern="[0-9]{6}"
            value={code}
            onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))}
            required
          />
          <button type="submit" disabled={busy !== null || needsNewCode || code.length !== 6} className={`mt-4 ${authButton}`}>
            <AuthIcon name="check" />
            {busy === 'verifying' ? 'Verifying…' : 'Verify email'}
          </button>
        </form>
      )}

      {notice && <p role="status" className="mt-4 text-sm text-[#12684f]">{notice}</p>}
      {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      <p className="mt-6 text-sm text-[#526d65]">
        Back to{' '}
        <Link to="/auth" className={authTextLink}>
          sign in
        </Link>
        {' · '}
        <Link to="/auth/register" className={authTextLink}>
          create an account
        </Link>
      </p>
    </AuthFrame>
  )
}

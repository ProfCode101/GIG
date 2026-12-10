import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { sendEmailVerificationCode, verifyEmailCode } from '../api'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'
import { useCountdown } from '../hooks'

/** What RegisterPage (or the sign-in page) passes when it sends people here. */
type VerifyEmailRouteState = {
  email?: string
  codeSent?: boolean
  resendAfterSeconds?: number
  sendError?: string
}

function readRouteState(state: unknown): VerifyEmailRouteState {
  return typeof state === 'object' && state !== null ? (state as VerifyEmailRouteState) : {}
}

function wrongCodeMessage(attemptsLeft: number | null) {
  if (attemptsLeft === null) return 'That code is incorrect or no longer active. Request a new code.'
  if (attemptsLeft === 1) return 'That code is incorrect. You have 1 attempt left before you’ll need a new code.'
  return `That code is incorrect. ${attemptsLeft} attempts left.`
}

export function VerifyEmailPage() {
  const initial = readRouteState(useLocation().state)
  const [email, setEmail] = useState(initial.email ?? '')
  const [code, setCode] = useState('')
  const [codeSent, setCodeSent] = useState(initial.codeSent === true)
  const [resendAt, setResendAt] = useState<number | null>(() =>
    initial.codeSent && initial.resendAfterSeconds ? Date.now() + initial.resendAfterSeconds * 1000 : null,
  )
  const { secondsLeft: resendSecondsLeft, display: resendDisplay } = useCountdown(resendAt)
  const [notice, setNotice] = useState(initial.codeSent ? `We sent a 6-digit code to ${initial.email}.` : '')
  const [error, setError] = useState(initial.sendError ?? '')
  /** The current code can't be used any more (expired or locked): only a new one helps. */
  const [needsNewCode, setNeedsNewCode] = useState(false)
  const [sending, setSending] = useState(false)
  const [verifying, setVerifying] = useState(false)
  const [verified, setVerified] = useState(false)

  async function handleSendCode(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    setError('')
    setNotice('')
    setSending(true)
    const result = await sendEmailVerificationCode(email.trim())
    setSending(false)

    if (result.status !== 'sent') {
      setError(result.message)
      return
    }
    setCodeSent(true)
    setNeedsNewCode(false)
    setCode('')
    setResendAt(Date.now() + result.resendAfterSeconds * 1000)
    // The backend gives the same reply for every email, so word this carefully.
    setNotice(
      `If ${email.trim()} belongs to an account that still needs verifying, a code is on its way. ` +
        'It expires in 10 minutes.',
    )
  }

  async function handleVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setNotice('')
    setVerifying(true)
    const result = await verifyEmailCode(email.trim(), code)
    setVerifying(false)

    if (result.status === 'verified') {
      setVerified(true)
    } else if (result.status === 'expired') {
      setNeedsNewCode(true)
      setError('This code has expired. Send a new code to continue.')
    } else if (result.status === 'too_many_attempts') {
      setNeedsNewCode(true)
      setError('Too many incorrect attempts, so this code is locked. Send a new code to continue.')
    } else if (result.status === 'invalid') {
      setError(wrongCodeMessage(result.attemptsLeft))
    } else {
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

  const coolingDown = codeSent && resendSecondsLeft > 0

  return (
    <AuthFrame title="Verify your email" description="Enter the 6-digit code we email you to activate your GIG account.">
      <form className="mt-7" onSubmit={(event) => void handleSendCode(event)}>
        <TextField
          id="verify-email"
          label="Email address"
          type="email"
          autoComplete="email"
          autoCapitalize="none"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value)
            setCodeSent(false)
            setNeedsNewCode(false)
            setResendAt(null)
            setCode('')
            setNotice('')
            setError('')
          }}
          required
        />
        <button type="submit" disabled={sending || coolingDown} className={`mt-4 ${authButton}`}>
          <AuthIcon name="lock" />
          {sending
            ? 'Sending code…'
            : coolingDown
              ? `Resend code in ${resendDisplay}`
              : codeSent
                ? 'Send a new code'
                : 'Send verification code'}
        </button>
      </form>

      {codeSent && (
        <form className="mt-6 border-t border-[#d7e2de] pt-6" onSubmit={(event) => void handleVerify(event)}>
          <TextField
            id="verify-email-code"
            label="6-digit verification code"
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="000000"
            maxLength={6}
            pattern="[0-9]{6}"
            value={code}
            onChange={(event) => {
              setCode(event.target.value.replace(/\D/g, '').slice(0, 6))
              if (!needsNewCode) setError('')
            }}
            hint="Check your spam folder if the email hasn’t arrived."
            inputClassName="tracking-[0.5em] tabular-nums"
            autoFocus
            required
          />
          <button type="submit" disabled={verifying || needsNewCode || code.length < 6} className={`mt-4 ${authButton}`}>
            <AuthIcon name="check" />
            {verifying ? 'Verifying…' : 'Verify email'}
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

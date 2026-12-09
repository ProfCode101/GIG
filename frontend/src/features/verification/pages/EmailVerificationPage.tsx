import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { VerificationCodeInput } from '../components/VerificationCodeInput'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'
import { useEmailVerification, useNationalIdDraft } from '../hooks'

export function EmailVerificationPage() {
  const { progress } = useNationalIdDraft()
  const [email, setEmail] = useState(progress?.email ?? '')
  const { sentTo, code, secondsLeft, verified, error, sendError, busy, needsNewCode, sendCode, changeCode, verifyCode } =
    useEmailVerification()
  const resendIn = `${String(Math.floor(secondsLeft / 60)).padStart(2, '0')}:${String(secondsLeft % 60).padStart(2, '0')}`

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (sentTo) {
      void verifyCode()
    } else {
      void sendCode(email.trim())
    }
  }

  return (
    <VerificationFrame step={1} title={verified ? 'Email verified' : 'First, your email address.'}>
    {verified ? (
      <p role="status" className="mt-3 text-sm text-[#526d65]">{sentTo} is verified. {progress ? 'Continue to the next step.' : 'Sign in to continue.'}</p>
    ) : (
      <>
        <p className="mt-2 text-sm text-[#526d65]">
          {sentTo ? 'Enter the six-digit verification code below.' : 'Enter your email address to request a one-time code.'}
        </p>

        <form className="mt-5" onSubmit={handleSubmit}>
          <label htmlFor="verification-email" className="text-sm font-semibold">Email address</label>
          <input
            id="verification-email"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            readOnly={Boolean(progress?.email || sentTo)}
            required
            className="mt-2 block h-[50px] w-full rounded-xl border border-[#d7e2de] px-3.5 text-sm placeholder:text-[#526d65] focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]"
          />

          {sentTo && (
            <>
              <div role="status" className="my-5 flex items-start gap-3 rounded-xl bg-[#e6f6f1] p-4">
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="size-5 shrink-0">
                  <circle cx="12" cy="12" r="9" /><path d="m8 12 2.5 2.5L16 9" />
                </svg>
                <div className="min-w-0">
                  <p className="text-sm font-semibold">Check your inbox</p>
                  <p id="verification-code-help" className="mt-0.5 text-xs break-words text-[#435f57]">
                    If <strong>{sentTo}</strong> needs verifying, we sent it a 6-digit code. It expires in 10 minutes.
                    Check your spam folder if it hasn’t arrived.
                  </p>
                </div>
              </div>

              <VerificationCodeInput code={code} error={error} onChange={changeCode} />
              <p id="verification-resend" className="mt-2 text-xs text-[#526d65]">
                Didn’t get it?{' '}
                {secondsLeft > 0 ? (
                  <>Resend code in <span className="tabular-nums">{resendIn}</span></>
                ) : (
                  <button type="button" onClick={() => void sendCode(sentTo)} disabled={busy} className="cursor-pointer font-semibold text-[#063830] underline disabled:opacity-60">
                    {needsNewCode ? 'Send a new code' : 'Resend code'}
                  </button>
                )}
              </p>
            </>
          )}

          {sendError && (
            <p role="alert" className="mt-4 text-sm text-red-700">
              {sendError}
              {!sentTo && secondsLeft > 0 && <> Try again in <span className="tabular-nums">{resendIn}</span>.</>}
            </p>
          )}

          <button
            type="submit"
            disabled={busy || (sentTo ? code.length < 6 || needsNewCode : secondsLeft > 0)}
            className={`mt-5 w-full ${verificationButton}`}
          >
            {sentTo ? (busy ? 'Checking…' : 'Verify & continue') : busy ? 'Sending code…' : 'Send verification code'}
          </button>
        </form>
      </>
    )}
    <div className="mt-8 text-center">
      <Link to={verified ? (progress ? "/verification/national-id" : "/auth") : "/"} className={verified ? verificationButton : "text-sm font-semibold hover:underline"}>
        {verified ? (progress ? 'Continue verification' : 'Sign in') : 'Finish later'}
      </Link>
    </div>
    {!progress && !verified && (
      <p className="mt-4 text-center text-sm text-[#526d65]">
        Already verified your email? <Link to="/auth" className="font-semibold underline">Sign in to resume verification</Link>
      </p>
    )}
    </VerificationFrame>
  )
}

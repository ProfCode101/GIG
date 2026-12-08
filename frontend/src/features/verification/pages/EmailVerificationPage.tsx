import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { VerificationCodeInput } from '../components/VerificationCodeInput'
import { VerificationFrame, verificationButton } from '../components/VerificationFrame'
import { demoVerificationCode, useEmailVerification } from '../hooks'

export function EmailVerificationPage() {
  const [email, setEmail] = useState('')
  const { sentTo, code, secondsLeft, verified, error, sendCode, changeCode, verifyCode } = useEmailVerification()

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (sentTo) {
      verifyCode()
    } else {
      sendCode(email.trim())
    }
  }

  return (
    <VerificationFrame step={1} title={verified ? 'Email verification demo complete' : 'First, your email address.'}>
    {verified ? (
      <p role="status" className="mt-3 text-sm text-[#526d65]">You entered the correct demo code for {sentTo}.</p>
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
            readOnly={Boolean(sentTo)}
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
                  <p className="text-sm font-semibold">Demo code ready</p>
                  <p id="verification-code-help" className="mt-0.5 text-xs break-words text-[#435f57]">
                    Use <strong>{demoVerificationCode}</strong> to test the email verification step.
                  </p>
                </div>
              </div>

              <VerificationCodeInput code={code} error={error} onChange={changeCode} />
              <p id="verification-resend" className="mt-2 text-xs text-[#526d65]">
                Didn’t get it?{' '}
                {secondsLeft > 0 ? (
                  <>Resend code in 00:{String(secondsLeft).padStart(2, '0')}</>
                ) : (
                  <button type="button" onClick={() => sendCode(sentTo)} className="cursor-pointer font-semibold text-[#063830] underline">
                    Resend code
                  </button>
                )}
              </p>
            </>
          )}

          <button type="submit" disabled={Boolean(sentTo) && code.length < 6} className={`mt-5 w-full ${verificationButton}`}>
            {sentTo ? 'Verify & continue' : 'Send verification code'}
          </button>
        </form>
      </>
    )}
    <div className="mt-8 text-center">
      <Link to={verified ? "/verification/national-id" : "/"} className={verified ? verificationButton : "text-sm font-semibold hover:underline"}>
        {verified ? 'Continue to national ID' : 'Finish later'}
      </Link>
    </div>
    <p className="mt-8 text-xs text-[#526d65]">Demo mode · Email delivery is simulated.</p>
    </VerificationFrame>
  )
}

/*
 * Not routed for now: accounts are verified by email (see VerifyEmailPage). Phone codes are
 * only printed by the backend's SMS stand-in. Re-add the /auth/verify-phone route to use it again.
 */
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import { sendPhoneOtp, verifyPhoneOtp } from '../api'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'
import type { Account } from '../types'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function VerifyPhonePage() {
  const location = useLocation()
  const routeState: unknown = location.state
  const initialPhone = isRecord(routeState) && typeof routeState.phone === 'string' ? routeState.phone : ''
  const initialCodeSent = isRecord(routeState) && routeState.codeSent === true
  const initialSendError = isRecord(routeState) && typeof routeState.sendError === 'string' ? routeState.sendError : ''
  const [phone, setPhone] = useState(initialPhone)
  const [code, setCode] = useState('')
  const [codeSent, setCodeSent] = useState(initialCodeSent)
  const [notice, setNotice] = useState(initialCodeSent ? 'A verification code has been sent to your phone.' : '')
  const [error, setError] = useState(initialSendError)
  const [sending, setSending] = useState(false)
  const [verifying, setVerifying] = useState(false)
  const [account, setAccount] = useState<Account | null>(null)

  async function handleSendCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setNotice('')
    setSending(true)
    try {
      await sendPhoneOtp(phone.trim())
      setCodeSent(true)
      setCode('')
      setNotice('If this number belongs to an unverified account, a code has been sent.')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to send a code. Please try again.')
    } finally {
      setSending(false)
    }
  }

  async function handleVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setNotice('')
    setVerifying(true)
    try {
      setAccount(await verifyPhoneOtp(phone.trim(), code.trim()))
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to verify the code. Please try again.')
    } finally {
      setVerifying(false)
    }
  }

  if (account) {
    return (
      <AuthFrame
        title="Phone number verified"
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
      title="Verify your phone"
      description="We’ll send a one-time code to confirm your phone number."
    >
      <form className="mt-7" onSubmit={handleSendCode}>
        <TextField
          id="verify-phone"
          label="Phone number"
          type="tel"
          autoComplete="tel"
          placeholder="01XXXXXXXXX"
          value={phone}
          onChange={(event) => {
            setPhone(event.target.value)
            setCodeSent(false)
            setCode('')
            setNotice('')
          }}
          required
        />
        <button type="submit" disabled={sending} className={`mt-4 ${authButton}`}>
          <AuthIcon name="lock" />
          {sending ? 'Sending code…' : codeSent ? 'Resend code' : 'Send verification code'}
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
          <button type="submit" disabled={verifying} className={`mt-4 ${authButton}`}>
            <AuthIcon name="check" />
            {verifying ? 'Verifying…' : 'Verify phone'}
          </button>
        </form>
      )}

      {notice && <p role="status" className="mt-4 text-sm text-[#12684f]">{notice}</p>}
      {error && <p role="alert" className="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {import.meta.env.DEV && (
        <p className="mt-5 rounded-xl bg-[#e6f6f1] p-4 text-xs leading-relaxed text-[#435f57]">
          Local development: the SMS stand-in prints the code in the backend server output.
        </p>
      )}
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

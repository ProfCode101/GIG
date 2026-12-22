import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { registerAccount, sendEmailVerificationCode } from '../api'
import { rememberNewAccount } from '../newAccountHandoff' // [rabeya] continue to the ID check
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'
import type { EmailVerificationRouteState, UserRole } from '../types'

export function RegisterPage() {
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<UserRole>('client')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      const account = await registerAccount({
        full_name: fullName,
        email: email.trim(),
        phone: phone.trim(),
        password,
        role,
      })
      const accountEmail = account.email ?? email.trim()
      rememberNewAccount(accountEmail, password)
      const result = await sendEmailVerificationCode(accountEmail)
      const wait = result.status === 'sent'
        ? result.resendAfterSeconds
        : result.status === 'rate_limited' ? result.retryAfterSeconds : null
      const state: EmailVerificationRouteState = {
        email: accountEmail,
        codeSent: result.status === 'sent',
        resendAvailableAt: wait ? Date.now() + wait * 1000 : undefined,
        sendError: result.status === 'sent' ? undefined : result.message,
      }
      navigate('/auth/verify-email', { state })
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to create your account. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthFrame title="Create your GIG account" description="Join as a Client or Worker. You can get started in just a few steps.">
      <form className="mt-7 space-y-5" onSubmit={handleSubmit}>
        <TextField
          id="register-name"
          label="Full name"
          autoComplete="name"
          placeholder="Your name"
          maxLength={100}
          value={fullName}
          onChange={(event) => setFullName(event.target.value)}
          required
        />
        <TextField
          id="register-email"
          label="Email address"
          type="email"
          autoComplete="email"
          autoCapitalize="none"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <TextField
          id="register-phone"
          label="Phone number"
          type="tel"
          autoComplete="tel"
          placeholder="01XXXXXXXXX"
          hint="Use a Bangladeshi mobile number."
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
          required
        />
        <TextField
          id="register-password"
          label="Password"
          type="password"
          autoComplete="new-password"
          placeholder="At least 8 characters"
          minLength={8}
          maxLength={72}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />

        <fieldset>
          <legend className="text-sm font-semibold">I’m joining as a</legend>
          <div className="mt-3 grid grid-cols-2 gap-3">
            {(['client', 'worker'] as const).map((value) => (
              <label
                key={value}
                className={`flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border px-4 text-sm font-semibold capitalize focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-[#137a59] ${
                  role === value ? 'border-[#239f76] bg-[#e6f6f1]' : 'border-[#d7e2de] bg-white'
                }`}
              >
                <input
                  type="radio"
                  name="role"
                  value={value}
                  checked={role === value}
                  onChange={() => setRole(value)}
                  className="accent-[#137a59]"
                />
                {value}
              </label>
            ))}
          </div>
        </fieldset>

        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        <button type="submit" disabled={submitting} className={authButton}>
          <AuthIcon name="arrowUpRight" />
          {submitting ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      <p className="mt-6 text-sm text-[#526d65]">
        Already have an account?{' '}
        <Link to="/auth" className={authTextLink}>
          Sign in
        </Link>
      </p>
    </AuthFrame>
  )
}

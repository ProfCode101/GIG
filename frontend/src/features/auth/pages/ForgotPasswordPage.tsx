import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { requestPasswordReset } from '../api'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'
import { usePasswordResetFlow } from '../hooks'
import { resetPaths } from '../resetPaths'

export function ForgotPasswordPage() {
  const navigate = useNavigate()
  const { reset, updateReset } = usePasswordResetFlow()
  const [email, setEmail] = useState(reset.email)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = email.trim()
    setSending(true)
    setError('')

    const result = await requestPasswordReset(trimmed)
    setSending(false)

    if (result.status === 'not_found') {
      updateReset({ email: trimmed, codeExpiresAt: null, resendAvailableAt: null, resetToken: null })
      navigate(resetPaths.notFound)
      return
    }
    if (result.status !== 'sent') {
      setError(result.message)
      return
    }

    const now = Date.now()
    updateReset({
      email: trimmed,
      codeExpiresAt: now + result.expiresInSeconds * 1000,
      resendAvailableAt: now + result.resendAfterSeconds * 1000,
      resetToken: null,
    })
    navigate(resetPaths.verify)
  }

  return (
    <AuthFrame title="Forgot password?" description="Let’s get you back to your GIG account.">
      <form className="mt-6" onSubmit={handleSubmit}>
        <TextField
          id="reset-email"
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value)
            setError('')
          }}
          error={error}
          hint="Use the email address linked to your GIG account."
          required
        />
        <button type="submit" disabled={sending} className={`mt-5 ${authButton}`}>
          <AuthIcon name="arrowUpRight" />
          {sending ? 'Sending code…' : 'Send reset code'}
        </button>
      </form>

      <Link to={resetPaths.login} className={`mt-6 inline-block ${authTextLink}`}>
        Back to sign in
      </Link>

    </AuthFrame>
  )
}

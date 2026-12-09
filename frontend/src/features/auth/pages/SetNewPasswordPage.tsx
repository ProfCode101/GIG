import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { clearAccessToken } from '../../../shared/api/authToken'
import { resetPassword } from '../api'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { PasswordStrengthMeter } from '../../../shared/components/PasswordStrengthMeter'
import { TextField } from '../../../shared/components/TextField'
import { usePasswordResetFlow } from '../hooks'
import { getPasswordStrength, minPasswordLength, validateNewPassword } from '../../../shared/utils/passwordStrength'
import { resetPaths } from '../resetPaths'

export function SetNewPasswordPage() {
  const navigate = useNavigate()
  const { reset, updateReset } = usePasswordResetFlow()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [tokenInvalid, setTokenInvalid] = useState(false)

  if (!reset.resetToken) {
    return <Navigate to={resetPaths.request} replace />
  }

  const resetToken = reset.resetToken
  const passwordError = submitted ? validateNewPassword(password) : ''
  const confirmError = submitted && confirm !== password ? 'Passwords don’t match.' : ''

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (validateNewPassword(password) || confirm !== password) return

    setSaving(true)
    setError('')
    const result = await resetPassword(resetToken, password)
    setSaving(false)

    if (result.status !== 'done') {
      setError(result.message)
      setTokenInvalid(result.status === 'invalid_token')
      return
    }

    // A reset signs out every session, so any token saved in this browser no longer works.
    clearAccessToken()
    updateReset({ resetToken: null, codeExpiresAt: null, resendAvailableAt: null })
    navigate(resetPaths.done, { replace: true })
  }

  return (
    <AuthFrame title="Set a new password" description="Choose a strong password that you haven’t used before.">
      <form className="mt-6" onSubmit={handleSubmit} noValidate>
        <TextField
          id="new-password"
          label="New password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={passwordError}
          autoFocus
          required
        />
        <PasswordStrengthMeter strength={getPasswordStrength(password)} />
        <p className="mt-2 text-xs text-[#526d65]">
          Use at least {minPasswordLength} characters with a mix of letters, numbers and symbols.
        </p>

        <div className="mt-5">
          <TextField
            id="confirm-password"
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
            error={confirmError}
            required
          />
        </div>

        {error && (
          <p role="alert" className="mt-5 text-sm text-red-700">
            {error}{' '}
            {tokenInvalid && (
              <Link to={resetPaths.request} className="font-semibold underline">
                Request a new code
              </Link>
            )}
          </p>
        )}

        <button type="submit" disabled={saving || tokenInvalid} className={`mt-5 ${authButton}`}>
          <AuthIcon name="arrowUpRight" />
          {saving ? 'Updating…' : 'Update password'}
        </button>
      </form>

      <Link to={resetPaths.login} className={`mt-6 inline-block ${authTextLink}`}>
        Back to sign in
      </Link>
    </AuthFrame>
  )
}

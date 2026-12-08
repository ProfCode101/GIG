import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { resetPassword } from '../api'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { PasswordStrengthMeter } from '../components/PasswordStrengthMeter'
import { TextField } from '../components/TextField'
import { usePasswordResetFlow } from '../hooks'
import { getPasswordStrength, minPasswordLength } from '../passwordStrength'
import { resetPaths } from '../resetPaths'

const maxPasswordBytes = 72

function validatePassword(password: string) {
  if (password.length < minPasswordLength) return `Use at least ${minPasswordLength} characters.`
  if (new TextEncoder().encode(password).length > maxPasswordBytes) return 'That password is too long. Try a shorter one.'
  return ''
}

export function SetNewPasswordPage() {
  const navigate = useNavigate()
  const { reset, updateReset } = usePasswordResetFlow()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [saving, setSaving] = useState(false)

  if (!reset.resetToken) {
    return <Navigate to={resetPaths.request} replace />
  }

  const resetToken = reset.resetToken
  const passwordError = submitted ? validatePassword(password) : ''
  const confirmError = submitted && confirm !== password ? 'Passwords don’t match.' : ''

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (validatePassword(password) || confirm !== password) return

    setSaving(true)
    await resetPassword(resetToken, password)
    updateReset({ resetToken: null, codeExpiresAt: null })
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

        <button type="submit" disabled={saving} className={`mt-5 ${authButton}`}>
          <AuthIcon name="arrowUpRight" />
          {saving ? 'Updating…' : 'Update password'}
        </button>
      </form>

      <Link to={resetPaths.login} className={`mt-6 inline-block ${authTextLink}`}>
        Back to login
      </Link>
    </AuthFrame>
  )
}

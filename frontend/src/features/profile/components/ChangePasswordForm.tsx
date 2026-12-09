import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { PasswordStrengthMeter } from '../../../shared/components/PasswordStrengthMeter'
import { TextField } from '../../../shared/components/TextField'
import { getPasswordStrength, minPasswordLength, validateNewPassword } from '../../../shared/utils/passwordStrength'
import { changePassword } from '../api'
import { SaveStatus } from './SaveStatus'

const emptyForm = { current: '', next: '', confirm: '' }

export function ChangePasswordForm({ email }: { email: string }) {
  const [form, setForm] = useState(emptyForm)
  const [submitted, setSubmitted] = useState(false)
  const [currentError, setCurrentError] = useState('')
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState({ message: '', tone: 'success' as 'success' | 'error' })

  const nextError =
    validateNewPassword(form.next) ||
    (form.next && form.next === form.current ? 'Choose a password you’re not using now.' : '')
  const confirmError = form.confirm !== form.next ? 'Passwords don’t match.' : ''

  function update(field: keyof typeof emptyForm, value: string) {
    setForm((current) => ({ ...current, [field]: value }))
    if (field === 'current') setCurrentError('')
    setStatus({ message: '', tone: 'success' })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (!form.current) {
      setCurrentError('Enter your current password.')
      return
    }
    if (nextError || confirmError) return

    setSaving(true)
    const result = await changePassword(form.current, form.next)
    setSaving(false)

    if (result.status === 'wrong_current_password') {
      setCurrentError('That’s not your current password.')
      return
    }
    if (result.status !== 'changed') {
      setStatus({ message: result.message, tone: 'error' })
      return
    }

    setForm(emptyForm)
    setSubmitted(false)
    setStatus({ message: 'Password changed. You’ve been signed out on your other devices.', tone: 'success' })
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-5">
      {/* Lets password managers link the new password to this account. */}
      <input type="text" name="username" autoComplete="username" value={email} readOnly hidden />

      <TextField
        id="current-password"
        label="Current password"
        type="password"
        autoComplete="current-password"
        value={form.current}
        onChange={(event) => update('current', event.target.value)}
        error={currentError}
        hint={
          <>
            Forgot it?{' '}
            <Link to="/auth/forgot-password" className="font-semibold text-[#063830] hover:underline">
              Reset your password
            </Link>
          </>
        }
        required
      />

      <div>
        <TextField
          id="new-password"
          label="New password"
          type="password"
          autoComplete="new-password"
          value={form.next}
          onChange={(event) => update('next', event.target.value)}
          error={submitted ? nextError : ''}
          required
        />
        <PasswordStrengthMeter strength={getPasswordStrength(form.next)} />
        <p className="mt-1 text-xs text-[#526d65]">
          Use at least {minPasswordLength} characters with a mix of letters, numbers and symbols.
        </p>
      </div>

      <TextField
        id="confirm-new-password"
        label="Confirm new password"
        type="password"
        autoComplete="new-password"
        value={form.confirm}
        onChange={(event) => update('confirm', event.target.value)}
        error={submitted ? confirmError : ''}
        required
      />

      <div className="flex flex-wrap items-center gap-3 border-t border-[#d7e2de] pt-6">
        <Button type="submit" disabled={saving}>
          {saving ? 'Updating…' : 'Update password'}
        </Button>
        <SaveStatus message={status.message} tone={status.tone} />
      </div>
    </form>
  )
}

import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { TextField } from '../../../shared/components/TextField'
import { AuthFrame, authButton, authTextLink } from '../../auth/components/AuthFrame'
import { AuthIcon } from '../../auth/components/AuthIcon'
import { registerAdmin } from '../api'

const adminDomain = '@admin.gig.com'

export function AdminRegisterPage() {
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [adminCode, setAdminCode] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [created, setCreated] = useState('')

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const address = email.trim().toLowerCase()
    if (!address.endsWith(adminDomain)) return setError(`Admin emails must end in ${adminDomain}`)
    setError('')
    setSubmitting(true)
    try {
      const result = await registerAdmin({ full_name: fullName, email: address, password, admin_code: adminCode })
      setCreated(result.email)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSubmitting(false)
    }
  }

  if (created) {
    return (
      <AuthFrame
        title="Admin account created"
        description={`Sign in with ${created} and the password you chose to open the admin panel.`}
        icon={
          <span className="grid size-12 place-items-center rounded-full bg-[#e6f6f1] text-[#137a59]">
            <AuthIcon name="check" className="size-6" />
          </span>
        }
      >
        <Link to="/auth" className={`mt-7 ${authButton}`}>
          Sign in as admin
          <AuthIcon name="arrowUpRight" />
        </Link>
      </AuthFrame>
    )
  }

  return (
    <AuthFrame title="Create an admin account" description="For the GIG team. You’ll need the admin code your team shares.">
      <form onSubmit={handleSubmit} className="mt-7 grid gap-5" noValidate>
        <TextField id="admin-name" label="Full name" autoComplete="name" value={fullName} onChange={(event) => setFullName(event.target.value)} required />
        <TextField
          id="admin-email"
          label="Admin email"
          type="email"
          autoComplete="username"
          placeholder={`yourname${adminDomain}`}
          hint={`Must end in ${adminDomain}`}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <TextField
          id="admin-password"
          label="Password"
          type="password"
          autoComplete="new-password"
          hint="Choose any password you like (at least 8 characters)."
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />
        <TextField
          id="admin-code"
          label="Admin code"
          type="password"
          autoComplete="off"
          value={adminCode}
          onChange={(event) => setAdminCode(event.target.value)}
          required
        />
        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        <button type="submit" disabled={submitting} className={authButton}>
          {submitting ? 'Creating account…' : 'Create admin account'}
        </button>
        <p className="text-center text-sm text-[#526d65]">
          Already an admin? <Link to="/auth" className={authTextLink}>Sign in</Link>
        </p>
      </form>
    </AuthFrame>
  )
}

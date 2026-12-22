import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { clearAccessToken, getCurrentAccount, login, saveAccessToken } from '../api'
import { resetPaths } from '../resetPaths'
import type { Account } from '../types'
import { AuthFrame, authButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { TextField } from '../../../shared/components/TextField'

export function AuthPage() {
  const { state } = useLocation()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [account, setAccount] = useState<Account | null>(null)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSubmitting(true)

    try {
      const result = await login(email.trim(), password)
      saveAccessToken(result.access_token)
      const account = await getCurrentAccount(result.access_token)
      const returnTo: unknown = state?.returnTo
      if (typeof returnTo === 'string' && returnTo.startsWith('/') && !returnTo.startsWith('//') && !returnTo.includes('\\')) {
        navigate(returnTo, { replace: true })
        return
      }
      setAccount(account)
      setPassword('')
    } catch (requestError) {
      clearAccessToken()
      setError(requestError instanceof Error ? requestError.message : 'Unable to sign in. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  function handleSignOut() {
    clearAccessToken()
    setAccount(null)
  }

  if (account) {
    return (
      <AuthFrame title={`Welcome, ${account.full_name.split(' ')[0]}`} description="You’re signed in to your GIG account.">
        <div className="mt-7 rounded-2xl border border-[#d7e2de] bg-white p-5">
          <p className="text-sm text-[#526d65]">Signed in as</p>
          <p className="mt-1 break-all font-semibold">{account.email}</p>
          <Link to="/" className={`mt-5 ${authButton}`}>
            Continue to GIG
            <AuthIcon name="arrowUpRight" />
          </Link>
          <button type="button" onClick={handleSignOut} className={`mt-3 ${authTextLink}`}>
            Sign out
          </button>
        </div>
      </AuthFrame>
    )
  }

  return (
    <AuthFrame
      title="Welcome back"
      description="Sign in to find work, post a gig, and manage your collaborations."
    >
      <form className="mt-7 space-y-5" onSubmit={handleSubmit}>
        <TextField
          id="login-email"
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
          id="login-password"
          label="Password"
          type="password"
          autoComplete="current-password"
          placeholder="Enter your password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
          hint={
            <Link to={resetPaths.request} className={authTextLink}>
              Forgot password?
            </Link>
          }
        />
        {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        <button type="submit" disabled={submitting} className={authButton}>
          <AuthIcon name="lock" />
          {submitting ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      <p className="mt-6 text-sm text-[#526d65]">
        New to GIG?{' '}
        <Link to="/auth/register" className={authTextLink}>
          Create an account
        </Link>
      </p>
      <p className="mt-3 text-sm text-[#526d65]">
        Need to confirm your email?{' '}
        <Link to="/auth/verify-email" state={{ email: email.trim() }} className={authTextLink}>
          Verify it here
        </Link>
      </p>
      {/* [rabeya] admins sign in with the form above; new admins create their account here */}
      <p className="mt-3 text-sm text-[#526d65]">
        Part of the GIG team?{' '}
        <Link to="/auth/admin-register" className={authTextLink}>
          Create an admin account
        </Link>
      </p>
    </AuthFrame>
  )
}

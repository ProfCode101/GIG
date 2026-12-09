import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { requestPasswordReset } from '../api'
import { useCountdown, usePasswordResetFlow } from '../hooks'
import { resetPaths } from '../resetPaths'
import { AuthFrame, authButton, authSecondaryButton, authTextLink } from './AuthFrame'
import { AuthIcon } from './AuthIcon'
import { ResultBadge } from './ResultBadge'
import type { AuthIconName } from './AuthIcon'

type NewCodeRequiredProps = {
  icon: AuthIconName
  title: string
  /** Explains why the old code no longer works. */
  reason: string
}

/** A dead-end for the current code: offers to send a fresh one or start over with another email. */
export function NewCodeRequired({ icon, title, reason }: NewCodeRequiredProps) {
  const navigate = useNavigate()
  const { reset, updateReset } = usePasswordResetFlow()
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  // The backend silently ignores requests inside the resend cooldown, so wait it out here.
  const { secondsLeft: waitSeconds, display: waitDisplay } = useCountdown(reset.resendAvailableAt)

  async function handleSendNewCode() {
    setSending(true)
    setError('')
    const result = await requestPasswordReset(reset.email)
    setSending(false)

    if (result.status === 'sent') {
      const now = Date.now()
      updateReset({
        codeExpiresAt: now + result.expiresInSeconds * 1000,
        resendAvailableAt: now + result.resendAfterSeconds * 1000,
        resetToken: null,
      })
      navigate(resetPaths.verify, { replace: true })
    } else if (result.status === 'not_found') {
      navigate(resetPaths.notFound, { replace: true })
    } else {
      setError(result.message)
    }
  }

  let description: ReactNode = `${reason} Request a new code to continue.`
  if (reset.email) {
    description = (
      <>
        {reason} We can send a new code to <strong className="font-semibold break-all text-[#063830]">{reset.email}</strong>.
      </>
    )
  }

  return (
    <AuthFrame icon={<ResultBadge icon={icon} tone="warning" />} title={title} description={description}>
      {error && (
        <p role="alert" className="mt-6 text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="mt-6 grid gap-3">
        {reset.email ? (
          <button type="button" onClick={handleSendNewCode} disabled={sending || waitSeconds > 0} className={authButton}>
            <AuthIcon name="arrowUpRight" />
            {sending ? 'Sending code…' : waitSeconds > 0 ? `Send a new code in ${waitDisplay}` : 'Send a new code'}
          </button>
        ) : (
          <Link to={resetPaths.request} className={authButton}>
            <AuthIcon name="arrowUpRight" />
            Request a new code
          </Link>
        )}
        {reset.email && (
          <Link to={resetPaths.request} className={authSecondaryButton}>
            Use a different email
          </Link>
        )}
      </div>

      <Link to={resetPaths.login} className={`mt-6 inline-block ${authTextLink}`}>
        Back to sign in
      </Link>
    </AuthFrame>
  )
}

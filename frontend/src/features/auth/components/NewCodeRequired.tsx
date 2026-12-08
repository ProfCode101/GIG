import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { requestPasswordReset } from '../api'
import { usePasswordResetFlow } from '../hooks'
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

  async function handleSendNewCode() {
    setSending(true)
    const result = await requestPasswordReset(reset.email)
    setSending(false)

    if (result.status === 'sent') {
      updateReset({ codeExpiresAt: Date.now() + result.expiresInSeconds * 1000, resetToken: null })
      navigate(resetPaths.verify, { replace: true })
    } else {
      navigate(resetPaths.notFound, { replace: true })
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
      <div className="mt-6 grid gap-3">
        {reset.email ? (
          <button type="button" onClick={handleSendNewCode} disabled={sending} className={authButton}>
            <AuthIcon name="arrowUpRight" />
            {sending ? 'Sending code…' : 'Send a new code'}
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
        Back to login
      </Link>
    </AuthFrame>
  )
}

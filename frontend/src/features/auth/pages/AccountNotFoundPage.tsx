import { Link } from 'react-router'
import { AuthFrame, authButton, authSecondaryButton, authTextLink } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { ResultBadge } from '../components/ResultBadge'
import { usePasswordResetFlow } from '../hooks'
import { resetPaths } from '../resetPaths'

export function AccountNotFoundPage() {
  const { reset } = usePasswordResetFlow()

  return (
    <AuthFrame
      icon={<ResultBadge icon="userX" tone="neutral" />}
      title="Account not found"
      description={
        reset.email ? (
          <>We couldn’t find a GIG account linked to <strong className="font-semibold break-all text-[#063830]">{reset.email}</strong>. Check for typos or try another email.</>
        ) : (
          'We couldn’t find a GIG account linked to that email. Check for typos or try another email.'
        )
      }
    >
      <div className="mt-6 grid gap-3">
        <Link to={resetPaths.request} className={authButton}>
          <AuthIcon name="arrowUpRight" />
          Try another email
        </Link>
        <Link to={resetPaths.signup} className={authSecondaryButton}>
          Create a GIG account
        </Link>
      </div>

      <Link to={resetPaths.login} className={`mt-6 inline-block ${authTextLink}`}>
        Back to sign in
      </Link>
    </AuthFrame>
  )
}

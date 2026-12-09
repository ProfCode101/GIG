import { Link } from 'react-router'
import { AuthFrame, authButton } from '../components/AuthFrame'
import { AuthIcon } from '../components/AuthIcon'
import { ResultBadge } from '../components/ResultBadge'
import { resetPaths } from '../resetPaths'

export function PasswordUpdatedPage() {
  return (
    <AuthFrame
      icon={<ResultBadge icon="check" tone="success" />}
      title="Password updated"
      description="Your password has been changed. For your safety, we’ve signed you out on all other devices. Log in with your new password to continue."
    >
      <Link to={resetPaths.login} className={`mt-6 ${authButton}`}>
        <AuthIcon name="arrowUpRight" />
        Back to login
      </Link>
    </AuthFrame>
  )
}

/*
 * Sign-in redirect and the "verify first" guard.
 *   - Admins go to the admin panel after signing in (if they landed on the home or sign-in page).
 *   - Members an admin hasn't approved yet (no documents, waiting, or rejected) can only use the home page,
 *     sign-in pages and the verification pages. Anything else sends them to /verification
 *     (no documents yet) or /verification/approval (waiting for an admin, or rejected).
 *   - Verified members go anywhere.
 * The backend enforces the same rule (posting and applying need an admin-verified account).
 */
import { useEffect, useRef } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { clearAccessToken, getAccessToken } from '../../../shared/api/authToken'
import { refreshMyAccess, useMyAccess } from '../../admin'

const adminHome = '/admin/verifications'
const approvalPage = '/verification/approval'
const statusPage = '/verification/status'

/** Pages a member who isn't verified may still open. */
function isOpenToUnverified(path: string) {
  return path === '/' || path.startsWith('/auth') || path.startsWith('/verification')
}

/** Pages where the member is still registering or resetting a password: decide after they leave. */
function isMidFlow(path: string) {
  return ['/auth/register', '/auth/verify-email', '/auth/forgot-password'].some((prefix) => path.startsWith(prefix))
}

export function VerificationRedirect() {
  const access = useMyAccess()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const handledToken = useRef<string | null>(null)
  const path = pathname.replace(/\/$/, '') || '/'

  // The face check ends on the status page: reload, so a fresh submission shows as "waiting for approval".
  useEffect(() => {
    if (path === statusPage) refreshMyAccess()
  }, [path])

  useEffect(() => {
    if (access.status !== 'ready') return
    const { is_admin: isAdmin, verification_status: status } = access.access
    const destination = status === 'not_submitted' ? '/verification' : approvalPage
    const firstLook = getAccessToken() !== handledToken.current

    if (isAdmin) {
      if (firstLook && !isMidFlow(path)) {
        handledToken.current = getAccessToken()
        if (path === '/' || path === '/auth') navigate(adminHome, { replace: true })
      }
      return
    }
    if (status === 'verified') return

    if (path === statusPage && status !== 'not_submitted') {
      navigate(approvalPage, { replace: true })
    } else if (!isOpenToUnverified(path)) {
      navigate(destination, { replace: true })
    } else if (firstLook && !isMidFlow(path)) {
      handledToken.current = getAccessToken()
      if (!path.startsWith('/verification')) navigate(destination, { replace: true })
    }
  }, [access, path, navigate])

  // Members who aren't verified can't open their profile (where "Sign out" lives), so give them a way out here.
  if (access.status !== 'ready' || access.access.is_admin || access.access.verification_status === 'verified') return null

  function signOut() {
    clearAccessToken()
    navigate('/auth', { replace: true })
  }

  const message = {
    not_submitted: 'Finish uploading your ID to unlock GIG.',
    pending: 'Your documents are waiting for admin approval.',
    rejected: 'Your verification was rejected. Submit new documents to unlock GIG.',
  }[access.access.verification_status]

  return (
    <div role="region" aria-label="Account status" className="fixed inset-x-0 bottom-4 z-40 flex justify-center px-4">
      <div className="flex max-w-full flex-wrap items-center gap-x-4 gap-y-2 rounded-2xl bg-[#03332b] px-5 py-3 text-sm text-white shadow-lg">
        <span aria-hidden="true">🔒</span>
        <span>{message}</span>
        <span className="flex gap-4 font-semibold">
          {path !== '/' && <Link to="/" className="underline-offset-4 hover:underline">Back to home</Link>}
          <button type="button" onClick={signOut} className="text-[#7fe0bd] underline-offset-4 hover:underline">Sign out</button>
        </span>
      </div>
    </div>
  )
}

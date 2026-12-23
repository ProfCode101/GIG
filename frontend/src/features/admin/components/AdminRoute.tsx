import { Navigate, Outlet, useLocation } from 'react-router'
import { useMyAccess } from '../accessStore'

/** Only admins see the pages inside. Signed-out users go to sign in; everyone else goes home. */
export function AdminRoute() {
  const access = useMyAccess()
  const { pathname } = useLocation()

  if (access.status === 'signed_out') return <Navigate to="/auth" replace state={{ returnTo: pathname }} />
  if (access.status === 'ready' && !access.access.is_admin) return <Navigate to="/" replace />
  if (access.status === 'ready') return <Outlet />

  return (
    <div role="status" className="rounded-2xl border border-[#d7e2de] bg-white p-10 text-center text-sm text-[#526d65]">
      {access.status === 'error' ? 'Could not check your access. Refresh the page to try again.' : 'Checking access…'}
    </div>
  )
}

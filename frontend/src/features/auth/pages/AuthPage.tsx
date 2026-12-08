import { Link } from 'react-router'
import { resetPaths } from '../resetPaths'

export function AuthPage() {
  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight">Authentication</h1>
      <p className="mt-3 text-[#526d65]">Sign-in and registration will live here.</p>
      <Link to={resetPaths.request} className="mt-4 inline-block text-sm font-semibold text-[#12684f] underline">
        Forgot password?
      </Link>
    </>
  )
}

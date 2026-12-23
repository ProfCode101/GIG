import { Link, NavLink } from 'react-router'
import { useAccountSession } from '../../features/auth'
import { useMyAccess } from '../../features/admin' // [rabeya] admin link
import { Avatar } from './Avatar'

const navigation = [
  { to: '/', label: 'Home' },
  { to: '/tasks', label: 'Find work', role: 'worker' },
  { to: '/offers', label: 'My applications', role: 'worker' },
  { to: '/tasks/new', label: 'Post a gig', role: 'client' },
  { to: '/client/jobs', label: 'My jobs', role: 'client' }, // [rabeya] view applicants and hire
  // { to: '/verification', label: 'Verification' },
] as const

const navLinkClass = 'py-1 decoration-2 underline-offset-4 hover:underline aria-[current=page]:underline'

const actionClass = 'inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-3 text-sm font-semibold text-[#032f26] hover:bg-[#39c094] aria-[current=page]:underline sm:px-5'

export function Header() {
  const { session, refreshAccount } = useAccountSession()
  const access = useMyAccess()
  // [rabeya] members see the work links only once an admin has verified them
  const memberLinks = access.status === 'ready' && (access.access.is_admin || access.access.verification_status === 'verified')
  const visibleNavigation = navigation.filter((item) => {

    return !('role' in item) || (memberLinks && session.status === 'authenticated' && session.account.roles.includes(item.role))
  },
  )

  return (
    <header className="bg-[#03332b] text-white">
      <div className="mx-auto flex min-h-21.75 w-full max-w-360 flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4 sm:gap-x-8 sm:px-10 xl:px-20">
        <Link to="/" aria-label="GIG home" className="text-[32px] leading-none font-bold tracking-tight">
          GIG.
        </Link>
        <nav aria-label="Main navigation" className="order-last flex w-full flex-wrap items-center gap-x-7 gap-y-2 text-sm md:order-0 md:w-auto">
          {visibleNavigation.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/' || to === '/tasks'}
              className={navLinkClass}
            >
              {label}
            </NavLink>
          ))}
          {session.status === 'authenticated' && memberLinks && (
            <NavLink to="/dashboard" className={navLinkClass}>Dashboard</NavLink>
          )}
          {session.status === 'authenticated' && memberLinks && access.status === 'ready' && !access.access.is_admin && (
            <NavLink to={`/profiles/${session.account.id}`} className={navLinkClass}>My public profile</NavLink>
          )}
          {session.status === 'authenticated' && memberLinks && access.status === 'ready' && !access.access.is_admin && (
            <NavLink to="/activity" className={navLinkClass}>Activity</NavLink> // [rabeya] activity history
          )}
          {access.status === 'ready' && access.access.is_admin && (
            <NavLink to="/admin/verifications" className={navLinkClass}>Admin</NavLink>
          )}
          {access.status === 'ready' && !memberLinks && (
            <NavLink to={access.access.verification_status === 'not_submitted' ? '/verification' : '/verification/approval'} className={navLinkClass}>Get verified</NavLink>
          )}
        </nav>
        <nav aria-label="Account navigation" className="ml-auto flex items-center gap-3 sm:gap-5">
          {session.status === 'signed_out' && (
            <>
              <NavLink to="/auth" end className="py-2 text-sm font-semibold underline-offset-4 hover:underline aria-[current=page]:underline">
                Log in
              </NavLink>
              <NavLink to="/auth/register" className={actionClass}>Register</NavLink>
            </>
          )}
          {session.status === 'authenticated' && (
            <>
              <details className="relative">
                <summary className="grid size-10 cursor-pointer list-none place-items-center rounded-full hover:bg-white/10 [&::-webkit-details-marker]:hidden">
                  <span className="sr-only">Notifications</span>
                  <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="size-5">
                    <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />
                  </svg>
                </summary>
                <div className="absolute right-0 z-20 mt-2 w-56 rounded-xl border border-[#d7e2de] bg-white p-4 text-sm text-[#526d65] shadow-md">
                  Notifications aren’t available yet.
                </div>
              </details>
              <NavLink
                to="/profile"
                aria-label={`Profile for ${session.account.full_name}`}
                className="flex min-w-0 items-center gap-2 rounded-full text-sm font-semibold underline-offset-4 hover:underline aria-[current=page]:underline"
              >
                <Avatar name={session.account.full_name} photoUrl={null} className="size-10 text-sm text-[#063830]" />

              </NavLink>
            </>
          )}
          {session.status === 'loading' && <span role="status" className="text-sm">Loading account…</span>}
          {session.status === 'error' && (
            <button type="button" onClick={refreshAccount} className="text-sm font-semibold underline">Retry account lookup</button>
          )}
        </nav>
      </div>
    </header>
  )
}

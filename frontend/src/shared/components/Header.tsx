import { Link, NavLink } from 'react-router'
import { useAccountSession } from '../../features/auth'
import { Avatar } from './Avatar'

const navigation = [
  { to: '/', label: 'Home' },
  { to: '/tasks', label: 'Find work', role: 'worker' },
  { to: '/offers', label: 'My offers', role: 'worker' },
  { to: '/client/tasks/new', label: 'Post a gig', role: 'client' },
  { to: '/verification', label: 'Verification' },
] as const

const actionClass = 'inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-3 text-sm font-semibold text-[#032f26] hover:bg-[#39c094] aria-[current=page]:underline sm:px-5'

export function Header() {
  const { session, refreshAccount } = useAccountSession()
  const visibleNavigation = navigation.filter((item) =>
    !('role' in item) || (session.status === 'authenticated' && session.account.roles.includes(item.role)),
  )

  return (
    <header className="bg-[#03332b] text-white">
      <div className="mx-auto flex min-h-[87px] w-full max-w-[1440px] flex-wrap items-center gap-x-4 gap-y-3 px-5 py-4 sm:gap-x-8 sm:px-10 xl:px-20">
        <Link to="/" aria-label="GIG home" className="text-[32px] leading-none font-bold tracking-tight">
          GIG.
        </Link>
        <nav aria-label="Main navigation" className="order-last flex w-full flex-wrap items-center gap-x-7 gap-y-2 text-sm md:order-none md:w-auto">
          {visibleNavigation.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className="py-1 decoration-2 underline-offset-4 hover:underline aria-[current=page]:underline"
            >
              {label}
            </NavLink>
          ))}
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
              <NavLink to="/dashboard" className={actionClass}>Dashboard</NavLink>
              <NavLink
                to="/profile"
                aria-label={`Profile for ${session.account.full_name}`}
                className="flex min-w-0 items-center gap-2 rounded-full text-sm font-semibold underline-offset-4 hover:underline aria-[current=page]:underline"
              >
                <Avatar name={session.account.full_name} photoUrl={null} className="size-10 text-sm text-[#063830]" />
                <span className="hidden max-w-36 truncate lg:inline">{session.account.full_name}</span>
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

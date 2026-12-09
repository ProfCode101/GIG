import { Link, NavLink } from 'react-router'

const navigation = [
  { to: '/', label: 'Home' },
  { to: '/tasks', label: 'Find work' },
  { to: '/offers', label: 'My offers' },
  { to: '/verification', label: 'Verification' },
  { to: '/profile', label: 'Profile' },
]

export function Header() {
  return (
    <header className="bg-[#03332b] text-white">
      <div className="mx-auto flex min-h-[87px] w-full max-w-[1440px] flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4 sm:gap-x-10 sm:px-10 xl:px-20">
        <Link to="/" aria-label="GIG home" className="text-[32px] leading-none font-bold tracking-tight">
          GIG.
        </Link>
        <nav aria-label="Main navigation" className="order-last flex w-full flex-wrap items-center gap-x-7 gap-y-2 text-sm sm:order-none sm:w-auto">
          {navigation.map(({ to, label }) => (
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
        <NavLink
          to="/auth"
          className="ml-auto inline-flex min-h-12 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094] aria-[current=page]:underline"
        >
          Sign in
        </NavLink>
      </div>
    </header>
  )
}

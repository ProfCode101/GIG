import { NavLink } from 'react-router'

const navigation = [
  { to: '/', label: 'Home' },
  { to: '/auth', label: 'Auth' },
  { to: '/tasks', label: 'Tasks' },
]

export function Header() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-6 py-3">
        <span className="font-semibold">Gig Platform</span>
        <nav aria-label="Main navigation" className="flex flex-wrap gap-1">
          {navigation.map(({ to, label }) => (
            <NavLink
              key={to}
              to={to}
              end
              className="rounded-md px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 aria-[current=page]:bg-blue-50 aria-[current=page]:text-blue-800"
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  )
}

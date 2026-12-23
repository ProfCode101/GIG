import { Link } from 'react-router'

const columns = [
  {
    title: 'For clients',
    links: [
      { to: '/tasks/new', label: 'Post a gig' },
      { to: '/tasks', label: 'Browse categories' },
      { to: '/how-escrow-works', label: 'How escrow works' },
    ],
  },
  {
    title: 'For workers',
    links: [
      { to: '/tasks', label: 'Find work' },
      { to: '/verification', label: 'Get verified' },
      { to: '/auth/register', label: 'Create an account' },
    ],
  },
  {
    title: 'Company',
    links: [
      { to: '/', label: 'About GIG' },
      { to: '/trust-and-safety', label: 'Trust & safety' },
      { to: '/help', label: 'Help center' },
    ],
  },
]

export function Footer() {
  return (
    <footer className="bg-[#03332b] text-white">
      <div className="mx-auto grid w-full max-w-[1440px] gap-10 px-5 py-12 sm:px-10 md:grid-cols-[1.5fr_repeat(3,1fr)] xl:px-20">
        <div>
          <Link to="/" aria-label="GIG home" className="text-[32px] leading-none font-bold tracking-tight">
            GIG.
          </Link>
          <p className="mt-4 max-w-xs text-sm text-white/70">
            Verified people, protected payments. Get things done with confidence.
          </p>
        </div>
        {columns.map(({ title, links }) => (
          <nav key={title} aria-label={title}>
            <h2 className="text-sm font-semibold">{title}</h2>
            <ul className="mt-4 space-y-2.5 text-sm text-white/70">
              {links.map(({ to, label }) => (
                <li key={label}>
                  <Link to={to} className="hover:text-white hover:underline">
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t border-white/10">
        <p className="mx-auto w-full max-w-[1440px] px-5 py-5 text-xs text-white/60 sm:px-10 xl:px-20">© 2026 GIG. All rights reserved.</p>
      </div>
    </footer>
  )
}

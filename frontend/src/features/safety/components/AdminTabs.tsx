import { NavLink } from 'react-router'

const tabs = [
  { to: '/admin/verifications', label: 'Identity verification' },
  { to: '/admin/reports', label: 'Reports' },
  { to: '/admin/members', label: 'Members' },
]

/** Links between the admin panel's pages. */
export function AdminTabs() {
  return (
    <nav aria-label="Admin panel" className="mb-6 flex flex-wrap gap-2">
      {tabs.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          className={({ isActive }) =>
            `inline-flex min-h-10 items-center rounded-full border px-4 text-sm font-semibold ${isActive ? 'border-[#03332b] bg-[#03332b] text-white' : 'border-[#d7e2de] bg-white hover:bg-[#f2f6f5]'}`
          }
        >
          {tab.label}
        </NavLink>
      ))}
    </nav>
  )
}

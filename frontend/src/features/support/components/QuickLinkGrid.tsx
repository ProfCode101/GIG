import { Link } from 'react-router'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import type { QuickLink } from '../types'

export function QuickLinkGrid({ links }: { links: QuickLink[] }) {
  return (
    <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
      {links.map(({ icon, title, description, to }) => (
        <li key={to}>
          <Link
            to={to}
            className="group flex h-full flex-col rounded-2xl border border-[#d7e2de] bg-white p-6 hover:border-[#2bad80] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]"
          >
            <span className="grid size-11 place-items-center rounded-xl bg-[#e6f6f1]">
              <LandingIcon name={icon} />
            </span>
            <span className="mt-5 flex items-center gap-2 text-lg font-semibold group-hover:underline">
              {title}
              <LandingIcon name="arrow" className="size-4" />
            </span>
            <span className="mt-2 text-sm leading-relaxed text-[#526d65]">{description}</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

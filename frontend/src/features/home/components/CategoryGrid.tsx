import { Link } from 'react-router'
import { categories } from '../content'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { LandingSection, SectionHeading } from '../../../shared/components/LandingSection'

export function CategoryGrid() {
  return (
    <LandingSection labelledBy="categories-title" className="bg-white">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <SectionHeading
          id="categories-title"
          title="Find your kind of GIG"
          description="From homework help to home repairs — pick a category and meet verified people ready to work."
        />
        <Link
          to="/tasks"
          className="inline-flex items-center gap-2 rounded-xl border border-[#d7e2de] px-4 py-2.5 text-sm font-medium hover:bg-[#e6f6f1]"
        >
          View all categories
          <LandingIcon name="arrow" className="size-4" />
        </Link>
      </div>

      <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {categories.map(({ icon, title, description, to }) => (
          <li key={title}>
            <Link
              to={to}
              className="group flex h-full items-start gap-4 rounded-2xl border border-[#d7e2de] bg-[#f2f6f5] p-5 transition hover:border-[#2bad80] hover:bg-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]"
            >
              <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-white group-hover:bg-[#baf3e9]">
                <LandingIcon name={icon} />
              </span>
              <span className="flex-1">
                <span className="block font-semibold">{title}</span>
                <span className="mt-1 block text-sm text-[#526d65]">{description}</span>
              </span>
              <LandingIcon name="arrow" className="mt-1 size-4 shrink-0 text-[#526d65] transition group-hover:translate-x-0.5 group-hover:text-[#063830]" />
            </Link>
          </li>
        ))}
      </ul>
    </LandingSection>
  )
}

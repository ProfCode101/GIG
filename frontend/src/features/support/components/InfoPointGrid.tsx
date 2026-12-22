import { LandingIcon } from '../../../shared/components/LandingIcon'
import type { InfoPoint } from '../types'

type InfoPointGridProps = {
  points: InfoPoint[]
  /** Show a step number on each card, for ordered processes. */
  numbered?: boolean
}

export function InfoPointGrid({ points, numbered = false }: InfoPointGridProps) {
  const List = numbered ? 'ol' : 'ul'
  const columns = points.length % 3 === 0 ? 'lg:grid-cols-3' : 'lg:grid-cols-4'

  return (
    <List className={`mt-10 grid gap-5 sm:grid-cols-2 ${columns}`}>
      {points.map(({ icon, title, description }, index) => (
        <li key={title} className="rounded-2xl border border-[#d7e2de] bg-white p-6">
          <div className="flex items-center justify-between">
            <span className="grid size-11 place-items-center rounded-xl bg-[#e6f6f1]">
              <LandingIcon name={icon} />
            </span>
            {numbered && <span className="text-xs font-semibold text-[#526d65]">0{index + 1}</span>}
          </div>
          <h3 className="mt-5 text-lg font-semibold">{title}</h3>
          <p className="mt-2 text-sm leading-relaxed text-[#526d65]">{description}</p>
        </li>
      ))}
    </List>
  )
}

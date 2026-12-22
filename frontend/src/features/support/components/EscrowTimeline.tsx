import { LandingIcon } from '../../../shared/components/LandingIcon'
import type { EscrowStep } from '../types'

const actorStyle: Record<EscrowStep['actor'], string> = {
  Client: 'bg-[#baf3e9] text-[#063830]',
  Worker: 'bg-[#03332b] text-white',
}

export function EscrowTimeline({ steps }: { steps: EscrowStep[] }) {
  return (
    <ol className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {steps.map(({ icon, actor, title, description }, index) => (
        <li key={title} className="flex flex-col rounded-2xl border border-[#d7e2de] bg-white p-6">
          <div className="flex items-center justify-between gap-3">
            <span className="grid size-11 place-items-center rounded-xl bg-[#e6f6f1]">
              <LandingIcon name={icon} />
            </span>
            <span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase ${actorStyle[actor]}`}>
              {actor}
            </span>
          </div>
          <p className="mt-5 text-xs font-semibold text-[#526d65]">Step {index + 1}</p>
          <h3 className="mt-1 text-lg font-semibold">{title}</h3>
          <p className="mt-2 text-sm leading-relaxed text-[#526d65]">{description}</p>
        </li>
      ))}
    </ol>
  )
}

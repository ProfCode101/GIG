import { Link } from 'react-router'
import { protectionPoints } from '../content'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { LandingSection, SectionHeading } from '../../../shared/components/LandingSection'

export function ProtectionSection() {
  return (
    <LandingSection labelledBy="protection-title">
      <div className="grid items-start gap-10 lg:grid-cols-2 lg:gap-16">
        <div>
          <SectionHeading
            id="protection-title"
            eyebrow="Trust & safety"
            title="Work with people. Backed by protection."
            description="Verification, escrow and fair dispute resolution are built into every job, so you can focus on getting it done."
          />
          <Link
            to="/trust-and-safety"
            className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-[#12684f] underline decoration-2 underline-offset-4"
          >
            See how we keep you safe
            <LandingIcon name="arrow" className="size-4" />
          </Link>
        </div>

        <ul className="divide-y divide-[#d7e2de] rounded-2xl border border-[#d7e2de] bg-white">
          {protectionPoints.map(({ icon, title, description }) => (
            <li key={title} className="flex gap-4 p-5 sm:p-6">
              <span className="grid size-10 shrink-0 place-items-center rounded-full bg-[#baf3e9]">
                <LandingIcon name={icon} />
              </span>
              <div>
                <h3 className="font-semibold">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-[#526d65]">{description}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </LandingSection>
  )
}

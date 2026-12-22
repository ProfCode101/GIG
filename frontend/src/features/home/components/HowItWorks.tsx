import { Link } from 'react-router'
import { steps } from '../content'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { LandingSection, SectionHeading } from '../../../shared/components/LandingSection'

export function HowItWorks() {
  return (
    <LandingSection labelledBy="how-it-works-title">
      <SectionHeading
        id="how-it-works-title"
        eyebrow="How it works"
        title="From “what if” to work well done."
        description="Four simple steps, with your money protected at every one of them."
        centered
      />
      <ol className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map(({ icon, title, description }, index) => (
          <li key={title} className="rounded-2xl border border-[#d7e2de] bg-white p-6">
            <div className="flex items-center justify-between">
              <span className="grid size-11 place-items-center rounded-xl bg-[#e6f6f1]">
                <LandingIcon name={icon} />
              </span>
              <span className="text-xs font-semibold text-[#526d65]">0{index + 1}</span>
            </div>
            <h3 className="mt-5 text-lg font-semibold">{title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-[#526d65]">{description}</p>
          </li>
        ))}
      </ol>
      <p className="mt-8 text-center">
        <Link
          to="/how-escrow-works"
          className="inline-flex items-center gap-2 text-sm font-semibold text-[#12684f] underline decoration-2 underline-offset-4"
        >
          Learn how escrow works
          <LandingIcon name="arrow" className="size-4" />
        </Link>
      </p>
    </LandingSection>
  )
}

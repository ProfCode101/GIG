import { steps } from '../content'
import { LandingIcon } from './LandingIcon'
import { LandingSection, SectionHeading } from './LandingSection'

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
    </LandingSection>
  )
}

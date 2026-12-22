import { Link } from 'react-router'
import { LandingSection, primaryLink, secondaryLink } from '../../../shared/components/LandingSection'

type CtaLink = { to: string; label: string }

type GuideCtaProps = {
  title: string
  description: string
  primary: CtaLink
  secondary: CtaLink
  /** Section background, so the page keeps alternating backgrounds. */
  className?: string
}

export function GuideCta({ title, description, primary, secondary, className = 'bg-white' }: GuideCtaProps) {
  return (
    <LandingSection labelledBy="guide-cta-title" className={className}>
      <div className="mx-auto max-w-2xl text-center">
        <h2 id="guide-cta-title" className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
          {title}
        </h2>
        <p className="mt-3 text-[15px] text-[#526d65]">{description}</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link className={primaryLink} to={primary.to}>
            {primary.label}
          </Link>
          <Link className={secondaryLink} to={secondary.to}>
            {secondary.label}
          </Link>
        </div>
      </div>
    </LandingSection>
  )
}

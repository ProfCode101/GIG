import { Link } from 'react-router'
import { LandingSection, primaryLink, secondaryLink } from '../../../shared/components/LandingSection'

export function FinalCta() {
  return (
    <LandingSection labelledBy="final-cta-title" className="bg-white">
      <div className="mx-auto max-w-2xl text-center">
        <h2 id="final-cta-title" className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
          Your next great project starts with trust.
        </h2>
        <p className="mt-3 text-[15px] text-[#526d65]">
          Post a gig for free, or get verified and start earning today.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link className={primaryLink} to="/tasks/new">
            Post a gig
          </Link>
          <Link className={secondaryLink} to="/verification">
            Become a worker
          </Link>
        </div>
      </div>
    </LandingSection>
  )
}

import { Link } from 'react-router'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { LandingSection, primaryLink, secondaryLink, SectionHeading } from '../../../shared/components/LandingSection'
import { EscrowTimeline } from '../components/EscrowTimeline'
import { FaqList } from '../components/FaqList'
import { FeeExample } from '../components/FeeExample'
import { GuideCta } from '../components/GuideCta'
import { InfoPointGrid } from '../components/InfoPointGrid'
import { PageHero } from '../components/PageHero'
import { escrowFaqs, escrowProtections, escrowSteps } from '../content'

export function EscrowGuidePage() {
  return (
    <>
      <PageHero
        icon="shield"
        eyebrow="How escrow works"
        title="Your money waits safely until the job is done."
        description="Clients pay upfront into escrow, so workers know the money is there. Nothing is released to the worker until the client approves the finished work."
      >
        <Link className={primaryLink} to="/tasks/new">
          Post a gig
          <LandingIcon name="arrow" className="size-4" />
        </Link>
        <Link className={secondaryLink} to="/help">
          Visit the help center
        </Link>
      </PageHero>

      <LandingSection labelledBy="escrow-steps-title">
        <SectionHeading
          id="escrow-steps-title"
          eyebrow="Step by step"
          title="From posting to payment"
          description="Each step unlocks the next, and the money stays in escrow until the very last one."
        />
        <EscrowTimeline steps={escrowSteps} />
      </LandingSection>

      <LandingSection labelledBy="fees-title" className="bg-white">
        <SectionHeading
          id="fees-title"
          eyebrow="Fees"
          title="Where every taka goes"
          description="An example for a ৳1,000 job. Posting a gig and applying for one are always free."
        />
        <div className="mt-10">
          <FeeExample />
        </div>
      </LandingSection>

      <LandingSection labelledBy="protections-title">
        <SectionHeading id="protections-title" eyebrow="If plans change" title="Protected at every step" />
        <InfoPointGrid points={escrowProtections} />
      </LandingSection>

      <LandingSection labelledBy="escrow-faq-title" className="bg-white">
        <div className="grid items-start gap-10 lg:grid-cols-[1fr_1.5fr] lg:gap-16">
          <SectionHeading
            id="escrow-faq-title"
            eyebrow="Questions"
            title="Escrow, answered"
            description="More questions? The help center covers accounts, verification and applications."
          />
          <FaqList faqs={escrowFaqs} />
        </div>
      </LandingSection>

      <GuideCta
        title="Ready to get started?"
        description="Post a gig and fund it in a few minutes, or get verified and start applying."
        primary={{ to: '/tasks/new', label: 'Post a gig' }}
        secondary={{ to: '/trust-and-safety', label: 'Read about trust & safety' }}
        className=""
      />
    </>
  )
}

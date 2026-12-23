import { Link } from 'react-router'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { LandingSection, primaryLink, secondaryLink, SectionHeading } from '../../../shared/components/LandingSection'
import { GuideCta } from '../components/GuideCta'
import { InfoPointGrid } from '../components/InfoPointGrid'
import { PageHero } from '../components/PageHero'
import { SafetyTips } from '../components/SafetyTips'
import { safetyPromises, safetyTips, verificationSteps } from '../content'

export function TrustSafetyPage() {
  return (
    <>
      <PageHero
        icon="shield"
        eyebrow="Trust & safety"
        title="Real people. Protected payments. Fair play."
        description="GIG is built so that clients and workers can trust each other before they meet. Here is how we keep everyone safe."
      >
        <Link className={primaryLink} to="/verification">
          Get verified
          <LandingIcon name="arrow" className="size-4" />
        </Link>
        <Link className={secondaryLink} to="/how-escrow-works">
          How escrow works
        </Link>
      </PageHero>

      <LandingSection labelledBy="verification-title">
        <SectionHeading
          id="verification-title"
          eyebrow="Verification"
          title="Every profile is checked"
          description="Members complete three checks before they can hire or be hired."
        />
        <InfoPointGrid points={verificationSteps} numbered />
      </LandingSection>

      <LandingSection labelledBy="promises-title" className="bg-white">
        <SectionHeading
          id="promises-title"
          eyebrow="Our promises"
          title="Built-in protection on every job"
        />
        <InfoPointGrid points={safetyPromises} />
      </LandingSection>

      <LandingSection labelledBy="tips-title">
        <div className="grid items-start gap-10 lg:grid-cols-[1fr_1.5fr] lg:gap-16">
          <SectionHeading
            id="tips-title"
            eyebrow="Stay safe"
            title="A few simple rules"
            description="Most problems start when a conversation or a payment moves off GIG. Keep everything here and you stay protected."
          />
          <SafetyTips tips={safetyTips} />
        </div>
      </LandingSection>

      <GuideCta
        title="Have a question about safety?"
        description="The help center answers the most common questions about accounts, payments and verification."
        primary={{ to: '/help', label: 'Visit the help center' }}
        secondary={{ to: '/auth/register', label: 'Create an account' }}
      />
    </>
  )
}

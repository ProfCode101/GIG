import { LandingSection, SectionHeading } from '../../../shared/components/LandingSection'
import { FaqList } from '../components/FaqList'
import { GuideCta } from '../components/GuideCta'
import { PageHero } from '../components/PageHero'
import { QuickLinkGrid } from '../components/QuickLinkGrid'
import { helpLinks, helpTopics } from '../content'

export function HelpCenterPage() {
  return (
    <>
      <PageHero
        icon="help"
        eyebrow="Help center"
        title="How can we help?"
        description="Answers to common questions about accounts, verification, posting gigs, applying for work and getting paid."
      />

      <LandingSection labelledBy="guides-title">
        <h2 id="guides-title" className="sr-only">
          Guides
        </h2>
        <QuickLinkGrid links={helpLinks} />
      </LandingSection>

      {helpTopics.map(({ id, title, faqs }, index) => (
        <LandingSection key={id} labelledBy={`${id}-title`} className={index % 2 === 0 ? 'bg-white' : ''}>
          <div className="grid items-start gap-10 lg:grid-cols-[1fr_1.5fr] lg:gap-16">
            <SectionHeading id={`${id}-title`} title={title} />
            <FaqList faqs={faqs} />
          </div>
        </LandingSection>
      ))}

      <GuideCta
        title="Still have questions?"
        description="Read how GIG keeps payments and people safe."
        primary={{ to: '/how-escrow-works', label: 'How escrow works' }}
        secondary={{ to: '/trust-and-safety', label: 'Trust & safety' }}
      />
    </>
  )
}

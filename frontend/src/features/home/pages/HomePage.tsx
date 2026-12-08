import { CategoryGrid } from '../components/CategoryGrid'
import { FinalCta } from '../components/FinalCta'
import { HeroSection } from '../components/HeroSection'
import { HowItWorks } from '../components/HowItWorks'
import { ProtectionSection } from '../components/ProtectionSection'
import { StatsBar } from '../components/StatsBar'
import { Testimonials } from '../components/Testimonials'

export function HomePage() {
  return (
    <>
      <HeroSection />
      <StatsBar />
      <HowItWorks />
      <CategoryGrid />
      <ProtectionSection />
      <Testimonials />
      <FinalCta />
    </>
  )
}

import { Link } from 'react-router'
import heroImage from '../../../assets/hero-freelancer.webp'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { primaryLink, secondaryLink } from '../../../shared/components/LandingSection'

export function HeroSection() {
  return (
    <section aria-labelledby="hero-title" className="bg-white">
      <div className="mx-auto grid w-full max-w-[1440px] items-center gap-12 px-5 py-14 sm:px-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:py-20 xl:px-20">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
            <LandingIcon name="shield" className="size-3.5" />
            Escrow-protected gig marketplace
          </span>
          <h1 id="hero-title" className="mt-5 text-4xl leading-[1.05] font-semibold tracking-tight sm:text-5xl xl:text-6xl">
            Hire verified talent.
            <br />
            Pay only when it’s done.
          </h1>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-[#526d65]">
            Tutors, movers, designers, technicians and more — every worker is ID-verified, and your payment
            waits safely in escrow until you approve the finished job.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link className={primaryLink} to="/tasks/new">
              Post a gig
              <LandingIcon name="arrow" className="size-4" />
            </Link>
            <Link className={secondaryLink} to="/tasks">
              Browse open work
            </Link>
          </div>
          <p className="mt-6 flex items-center gap-2 text-xs text-[#526d65]">
            <LandingIcon name="check" className="size-4 text-[#2bad80]" />
            Free to post. No payment is released without your approval.
          </p>
        </div>

        <HeroVisual />
      </div>
    </section>
  )
}

function HeroVisual() {
  return (
    <div className="mx-auto w-full max-w-[590px]">
      <img
        src={heroImage}
        alt="A smiling freelance designer reviewing printed brand concepts at her desk"
        width={584}
        height={407}
        className="aspect-[584/407] w-full rounded-3xl object-cover"
      />
      <div className="relative z-10 mx-4 -mt-16 rounded-2xl border border-[#d7e2de] bg-white p-5 shadow-xl shadow-[#063830]/10 sm:mx-6 sm:-mt-20 sm:p-6">
        <div className="flex items-center gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-[#baf3e9]">
            <LandingIcon name="shield" className="size-6" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm text-[#526d65]">Safely held in escrow</p>
            <p className="text-2xl font-semibold tracking-tight sm:text-3xl">৳ 1,200</p>
          </div>
          <span className="rounded-full bg-[#e6f6f1] px-3 py-1.5 text-xs font-semibold">Protected</span>
        </div>
        <p className="mt-4 border-t border-[#d7e2de] pt-4 text-sm text-[#526d65]">
          Great work first. Payment when you say so.
        </p>
      </div>
    </div>
  )
}

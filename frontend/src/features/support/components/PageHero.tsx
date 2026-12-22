import type { ReactNode } from 'react'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import type { IconName } from '../../../shared/components/LandingIcon'

type PageHeroProps = {
  icon: IconName
  eyebrow: string
  title: string
  description: string
  /** Optional actions shown under the description. */
  children?: ReactNode
}

export function PageHero({ icon, eyebrow, title, description, children }: PageHeroProps) {
  return (
    <section aria-labelledby="page-title" className="bg-white">
      <div className="mx-auto w-full max-w-[1440px] px-5 py-14 sm:px-10 lg:py-20 xl:px-20">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
            <LandingIcon name={icon} className="size-3.5" />
            {eyebrow}
          </span>
          <h1 id="page-title" className="mt-5 text-4xl leading-[1.05] font-semibold tracking-tight sm:text-5xl">
            {title}
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-relaxed text-[#526d65]">{description}</p>
          {children && <div className="mt-8 flex flex-wrap gap-3">{children}</div>}
        </div>
      </div>
    </section>
  )
}

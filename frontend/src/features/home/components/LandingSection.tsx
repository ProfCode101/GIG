import type { ReactNode } from 'react'

export const primaryLink =
  'inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#39c094] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]'

export const secondaryLink =
  'inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-[#d7e2de] bg-white px-5 text-sm font-medium hover:bg-[#e6f6f1] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]'

type LandingSectionProps = {
  children: ReactNode
  labelledBy?: string
  className?: string
}

export function LandingSection({ children, labelledBy, className = '' }: LandingSectionProps) {
  return (
    <section aria-labelledby={labelledBy} className={className}>
      <div className="mx-auto w-full max-w-[1440px] px-5 py-16 sm:px-10 lg:py-20 xl:px-20">{children}</div>
    </section>
  )
}

type SectionHeadingProps = {
  id: string
  eyebrow?: string
  title: string
  description?: string
  centered?: boolean
}

export function SectionHeading({ id, eyebrow, title, description, centered = false }: SectionHeadingProps) {
  return (
    <div className={centered ? 'mx-auto max-w-2xl text-center' : 'max-w-2xl'}>
      {eyebrow && (
        <span className="inline-flex rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
          {eyebrow}
        </span>
      )}
      <h2 id={id} className={`text-3xl leading-tight font-semibold tracking-tight sm:text-4xl ${eyebrow ? 'mt-4' : ''}`}>
        {title}
      </h2>
      {description && <p className="mt-3 text-[15px] leading-relaxed text-[#526d65]">{description}</p>}
    </div>
  )
}

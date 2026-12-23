import type { ReactNode } from 'react'

type PageShellProps = {
  eyebrow?: string
  title: string
  intro?: string
  children: ReactNode
}

/** The heading and spacing shared by the review pages. */
export function PageShell({ eyebrow, title, intro, children }: PageShellProps) {
  return (
    <section className="mx-auto w-full max-w-3xl py-8 text-[#063830]">
      {eyebrow && <p className="text-xs font-semibold tracking-wide text-[#526d65] uppercase">{eyebrow}</p>}
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-[#03332b] sm:text-4xl">{title}</h1>
      {intro && <p className="mt-3 max-w-xl text-[#526d65]">{intro}</p>}
      <div className="mt-6">{children}</div>
    </section>
  )
}

/** The green note that explains how reviews become public. */
export function FairReviewNotice() {
  return (
    <div className="mb-5 flex gap-3 rounded-xl bg-[#c9f1e2] p-4 text-sm text-[#063830]">
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="mt-0.5 size-5 shrink-0">
        <path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z" />
        <path d="M9 12l2 2 4-4" />
      </svg>
      <div>
        <p className="font-semibold">A fair review goes both ways</p>
        <p className="mt-0.5">Both people can leave a review. Reviews become public once both are submitted, or after 14 days.</p>
      </div>
    </div>
  )
}

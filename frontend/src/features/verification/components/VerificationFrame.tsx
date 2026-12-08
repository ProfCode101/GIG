import type { ReactNode } from 'react'
import { VerificationSteps } from './VerificationSteps'

export const verificationButton = 'inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-[#2bad80] px-4 py-3 text-sm font-semibold text-[#032f26] hover:bg-[#239f76] disabled:cursor-not-allowed disabled:opacity-65 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]'

type VerificationFrameProps = {
  step: 1 | 2 | 3
  title: string
  children: ReactNode
}

export function VerificationFrame({ step, title, children }: VerificationFrameProps) {
  return (
    <>
      <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
        Let’s make trust official.
      </h1>
      <p className="mt-3 text-[15px] text-[#526d65]">A verified profile helps everyone work with confidence.</p>

      <div className="mt-8 grid items-start gap-6 lg:grid-cols-[260px_minmax(0,1fr)] xl:grid-cols-[300px_minmax(0,1fr)] xl:gap-8">
        <VerificationSteps currentStep={step} />
        <section aria-labelledby="verification-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-[31px]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
              Step {step} of 3
            </span>
            <span className="text-xs text-[#526d65]">About 5 minutes</span>
          </div>
          <h2 id="verification-title" className="mt-6 text-2xl font-semibold tracking-tight sm:text-[28px]">{title}</h2>
          {children}
        </section>
      </div>
    </>
  )
}

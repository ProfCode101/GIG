import type { ReactNode } from 'react'
import type { VerificationStatus } from '../types'

type VerificationStatusCardProps = {
  status: VerificationStatus
  badge?: string
  title: string
  description: string
  children: ReactNode
}

export function VerificationStatusCard({ status, badge, title, description, children }: VerificationStatusCardProps) {
  const verified = status === 'succeeded'
  const failed = status === 'failed'
  const emblemBackground = failed ? 'bg-red-100' : 'bg-[#baf3e9]'
  const badgeStyle = verified ? 'bg-[#e6f6f1]' : failed ? 'bg-red-100 text-red-800' : 'bg-[#fdf2d7] text-[#754c0e]'

  return (
    <article aria-labelledby="verification-status-title" className="mx-auto mt-4 w-full max-w-[620px] rounded-2xl border border-[#d7e2de] bg-white p-6 sm:mt-8 sm:p-[39px]">
      <div className="text-center">
        <div className={`mx-auto grid size-[88px] place-items-center rounded-full ${emblemBackground}`}>
          <span className={`grid size-[60px] place-items-center rounded-full ${verified ? 'bg-[#408b3b] text-white' : failed ? 'bg-white text-red-700' : 'bg-white'}`}>
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="size-8">
              {verified ? (
                <path d="m4 12 5 5L20 6" />
              ) : failed ? (
                <><circle cx="12" cy="12" r="10" /><path d="M12 7v6m0 4h.01" /></>
              ) : (
                <><circle cx="12" cy="12" r="10" /><path d="M12 7v5h4" /></>
              )}
            </svg>
          </span>
        </div>

        <span className={`mt-5 inline-flex rounded-full px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase ${badgeStyle}`}>
          {badge ?? (verified ? 'Identity verified' : failed ? 'Verification failed' : 'Verification pending')}
        </span>
        <h1 id="verification-status-title" className="mt-6 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">{title}</h1>
        <p className="mt-6 text-[15px] leading-relaxed text-[#526d65]">{description}</p>
      </div>

      <div className="mt-5 border-t border-[#d7e2de] pt-5">
        {children}
      </div>
    </article>
  )
}

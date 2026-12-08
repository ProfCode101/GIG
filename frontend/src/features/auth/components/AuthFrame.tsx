import type { ReactNode } from 'react'
import { AuthShowcase } from './AuthShowcase'

export const authButton =
  'inline-flex min-h-12 w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#2bad80] px-4 py-3 text-sm font-semibold text-[#032f26] hover:bg-[#239f76] disabled:cursor-not-allowed disabled:opacity-65 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]'

export const authSecondaryButton =
  'inline-flex min-h-12 w-full cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#d7e2de] bg-white px-4 py-3 text-sm font-semibold hover:bg-[#e6f6f1] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]'

export const authTextLink = 'cursor-pointer text-sm font-semibold text-[#063830] hover:underline'

type AuthFrameProps = {
  title: string
  description: ReactNode
  /** Optional badge shown above the title, e.g. on result screens. */
  icon?: ReactNode
  children: ReactNode
}

export function AuthFrame({ title, description, icon, children }: AuthFrameProps) {
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,440px)_minmax(0,1fr)] lg:gap-16 xl:gap-24">
      <div className="order-last lg:order-first">
        <AuthShowcase />
      </div>

      <section aria-labelledby="auth-title" className="w-full max-w-[560px] lg:pt-6">
        {icon}
        <h1 id="auth-title" className={`text-3xl leading-tight font-semibold tracking-tight sm:text-4xl ${icon ? 'mt-5' : ''}`}>
          {title}
        </h1>
        <div className="mt-4 text-[15px] leading-relaxed text-[#526d65]">{description}</div>
        {children}
      </section>
    </div>
  )
}

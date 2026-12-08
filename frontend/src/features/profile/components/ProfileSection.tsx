import type { ReactNode } from 'react'

type ProfileSectionProps = {
  id: string
  title: string
  description: string
  children: ReactNode
}

export function ProfileSection({ id, title, description, children }: ProfileSectionProps) {
  return (
    <section aria-labelledby={`${id}-title`} id={id} className="scroll-mt-6 rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-8">
      <h2 id={`${id}-title`} className="text-xl font-semibold tracking-tight sm:text-2xl">
        {title}
      </h2>
      <p className="mt-1.5 text-sm text-[#526d65]">{description}</p>
      <div className="mt-6">{children}</div>
    </section>
  )
}

import { LandingIcon } from '../../../shared/components/LandingIcon'
import type { Faq } from '../types'

export function FaqList({ faqs }: { faqs: Faq[] }) {
  return (
    <ul className="divide-y divide-[#d7e2de] rounded-2xl border border-[#d7e2de] bg-white">
      {faqs.map(({ question, answer }) => (
        <li key={question}>
          <details className="group">
            <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 font-semibold focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[#137a59] sm:px-6 [&::-webkit-details-marker]:hidden">
              {question}
              <LandingIcon name="arrow" className="size-4 shrink-0 rotate-90 text-[#526d65] transition-transform group-open:-rotate-90" />
            </summary>
            <p className="px-5 pb-5 text-sm leading-relaxed text-[#526d65] sm:px-6">{answer}</p>
          </details>
        </li>
      ))}
    </ul>
  )
}

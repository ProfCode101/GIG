import { LandingIcon } from '../../../shared/components/LandingIcon'

export function SafetyTips({ tips }: { tips: string[] }) {
  return (
    <ul className="divide-y divide-[#d7e2de] rounded-2xl border border-[#d7e2de] bg-white">
      {tips.map((tip) => (
        <li key={tip} className="flex gap-3 p-5 text-sm leading-relaxed sm:p-6">
          <LandingIcon name="check" className="mt-0.5 size-5 shrink-0 text-[#2bad80]" />
          {tip}
        </li>
      ))}
    </ul>
  )
}

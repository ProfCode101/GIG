import { AuthIcon } from './AuthIcon'
import type { AuthIconName } from './AuthIcon'

const tones = {
  success: 'bg-[#baf3e9] text-[#063830]',
  warning: 'bg-[#fdf2d7] text-[#754c0e]',
  neutral: 'bg-[#e6eceb] text-[#063830]',
}

type ResultBadgeProps = {
  icon: AuthIconName
  tone: keyof typeof tones
}

export function ResultBadge({ icon, tone }: ResultBadgeProps) {
  return (
    <span className={`grid size-14 place-items-center rounded-full ${tones[tone]}`}>
      <AuthIcon name={icon} className="size-7" />
    </span>
  )
}

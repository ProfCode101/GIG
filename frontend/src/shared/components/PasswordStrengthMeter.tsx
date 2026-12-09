import type { PasswordStrength } from '../utils/passwordStrength'

const barColors = ['', 'bg-red-500', 'bg-amber-500', 'bg-[#7cc9a8]', 'bg-[#2bad80]']

type PasswordStrengthMeterProps = {
  strength: PasswordStrength
}

export function PasswordStrengthMeter({ strength }: PasswordStrengthMeterProps) {
  return (
    <div className="mt-3">
      <div aria-hidden="true" className="grid grid-cols-4 gap-1.5">
        {[1, 2, 3, 4].map((bar) => (
          <span key={bar} className={`h-1 rounded-full ${bar <= strength.score ? barColors[strength.score] : 'bg-[#d7e2de]'}`} />
        ))}
      </div>
      <p aria-live="polite" className="mt-3 min-h-4 text-xs font-semibold">
        {strength.label}
      </p>
    </div>
  )
}

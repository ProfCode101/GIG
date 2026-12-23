import { progressIndex, progressSteps } from '../service'
import type { MyJob } from '../types'

export function JobProgress({ status }: { status: MyJob['status'] }) {
  const reached: number = progressIndex(status)
  if (reached < 0) return null
  return (
    <div className="mt-4">
      <div aria-hidden="true" className="grid grid-cols-5 gap-1.5">
        {progressSteps.map((step, index) => (
          <span key={step} className={`h-1.5 rounded-full ${index <= reached ? 'bg-[#2bad80]' : 'bg-[#e6eeeb]'}`} />
        ))}
      </div>
      <p className="mt-2 text-xs text-[#526d65]">
        {progressSteps.map((step, index) => (
          <span key={step} className={index === reached ? 'font-semibold text-[#03332b]' : ''}>
            {index > 0 && ' → '}
            {step}
          </span>
        ))}
        <span className="sr-only">. Current step: {progressSteps[reached]}</span>
      </p>
    </div>
  )
}

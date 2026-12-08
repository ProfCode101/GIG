const steps = ['Email', 'National ID', 'Face check']

export function VerificationSteps({ currentStep }: { currentStep: 1 | 2 | 3 }) {
  return (
    <aside className="space-y-6" aria-label="Verification progress">
      <ol className="grid gap-5 rounded-2xl border border-[#d7e2de] bg-white p-5 sm:grid-cols-3 lg:grid-cols-1 lg:p-6">
        {steps.map((step, index) => (
          <li key={step} aria-current={index + 1 === currentStep ? 'step' : undefined} className="flex items-start gap-3">
            <span className={`grid size-8 shrink-0 place-items-center rounded-full text-sm font-semibold ${index < currentStep ? 'bg-[#baf3e9]' : 'bg-[#f2f6f5]'}`}>
              {index + 1 < currentStep ? '✓' : index + 1}
            </span>
            <div>
              <p className={`text-sm ${index + 1 === currentStep ? 'font-semibold' : ''}`}>{step}</p>
              <p className="mt-0.5 text-xs text-[#526d65]">
                {index + 1 < currentStep ? 'Completed' : index + 1 === currentStep ? 'In progress' : 'Up next'}
              </p>
            </div>
          </li>
        ))}
      </ol>
      <div className="flex items-start gap-3 rounded-xl bg-[#baf3e9] p-4">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="size-5 shrink-0">
          <path d="M12 3 20 6v5c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-3Z" />
          <path d="m9 12 2 2 4-4" />
        </svg>
        <div>
          <p className="text-sm font-semibold">Your identity stays yours</p>
          <p className="mt-0.5 text-xs leading-5 text-[#435f57]">
            Verification details stay off your public profile.
          </p>
        </div>
      </div>
    </aside>
  )
}

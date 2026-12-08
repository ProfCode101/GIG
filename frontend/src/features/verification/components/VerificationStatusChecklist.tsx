type VerificationStatusChecklistProps = {
  items: readonly string[]
  outlined?: boolean
}

export function VerificationStatusChecklist({ items, outlined }: VerificationStatusChecklistProps) {
  return (
    <ul className="space-y-5 text-sm">
      {items.map((item) => (
        <li key={item} className="flex items-center gap-2.5">
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="size-[18px] shrink-0">
            {outlined && <circle cx="12" cy="12" r="10" />}
            <path d={outlined ? 'm8 12 3 3 5-5' : 'm4 12 5 5L20 6'} />
          </svg>
          <span>{item}</span>
        </li>
      ))}
    </ul>
  )
}

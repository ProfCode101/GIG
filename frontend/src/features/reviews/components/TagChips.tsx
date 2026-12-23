import type { ReviewTag } from '../types'

type TagChipsProps = {
  tags: ReviewTag[]
  selected: string[]
  maxSelected: number
  disabled?: boolean
  onToggle: (code: string) => void
}

/** The "What stood out?" chips. Click a chip to pick it, click again to remove it. */
export function TagChips({ tags, selected, maxSelected, disabled = false, onToggle }: TagChipsProps) {
  return (
    <ul className="mt-2 flex flex-wrap gap-2">
      {tags.map((tag) => {
        const isOn = selected.includes(tag.code)
        const limitReached = !isOn && selected.length >= maxSelected
        return (
          <li key={tag.code}>
            <button
              type="button"
              aria-pressed={isOn}
              disabled={disabled || limitReached}
              onClick={() => onToggle(tag.code)}
              className={`inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-full border px-3 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12684f] disabled:cursor-not-allowed disabled:opacity-50 ${
                isOn
                  ? 'border-[#063830] bg-[#063830] text-white'
                  : 'border-[#c9d8d3] bg-[#f3f7f6] text-[#063830] hover:border-[#063830]'
              }`}
            >
              {isOn && (
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" className="size-3">
                  <path d="M5 12.5l4.5 4.5L19 7.5" />
                </svg>
              )}
              {tag.label}
            </button>
          </li>
        )
      })}
    </ul>
  )
}

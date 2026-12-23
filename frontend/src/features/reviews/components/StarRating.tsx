const ratingWords = ['', 'Poor', 'Fair', 'Good', 'Very good', 'Excellent']
const starPath = 'M12 3.2l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 17l-5.4 2.9 1.1-6.1L3.2 9.6l6.1-.8z'

function Star({ filled, className }: { filled: boolean; className: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill={filled ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinejoin="round"
      className={`${className} ${filled ? 'text-[#063830]' : 'text-[#a9bdb6]'}`}
    >
      <path d={starPath} />
    </svg>
  )
}

type StarRatingProps = {
  value: number
  onChange: (rating: number) => void
  disabled?: boolean
}

/** Five stars I can click. 0 means nothing is chosen yet. */
export function StarRating({ value, onChange, disabled = false }: StarRatingProps) {
  return (
    <div role="group" aria-label="Overall experience" className="mt-1 flex flex-wrap items-center gap-x-1">
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          aria-label={`${star} ${star === 1 ? 'star' : 'stars'}`}
          aria-pressed={value === star}
          disabled={disabled}
          onClick={() => onChange(star)}
          className="grid size-11 cursor-pointer place-items-center rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12684f] disabled:cursor-not-allowed"
        >
          <Star filled={star <= value} className="size-7" />
        </button>
      ))}
      <span className="ml-2 text-sm text-[#526d65]">
        {value > 0 ? `${value} / 5 · ${ratingWords[value]}` : 'Choose a rating'}
      </span>
    </div>
  )
}

/** Five stars that only show a rating. */
export function StarsDisplay({ value }: { value: number }) {
  return (
    <span className="inline-flex items-center gap-0.5">
      <span className="sr-only">{value} out of 5 stars</span>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star key={star} filled={star <= value} className="size-4" />
      ))}
    </span>
  )
}

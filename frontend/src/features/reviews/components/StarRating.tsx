import { useState } from 'react'

// Star widgets: StarDisplay shows a rating; StarInput lets the user choose one.

const labels = ['', 'Poor', 'Below expectations', 'Okay', 'Good', 'Excellent']

/** Five stars, read-only. */
export function StarDisplay({ rating, className = 'text-lg' }: { rating: number; className?: string }) {
  return (
    <span className={`tracking-[0.12em] ${className}`}>
      <span aria-hidden="true" className="text-[#f2a900]">{'★'.repeat(rating)}</span>
      <span aria-hidden="true" className="text-[#c9d6d2]">{'★'.repeat(5 - rating)}</span>
      <span className="sr-only">{rating} out of 5 stars</span>
    </span>
  )
}

type StarInputProps = { value: number; onChange: (rating: number) => void; disabled?: boolean }

/** Choose 1 to 5 stars. A radio group underneath, so it works with a keyboard and screen readers. */
export function StarInput({ value, onChange, disabled = false }: StarInputProps) {
  const [hover, setHover] = useState(0) // the star under the mouse, 0 when none
  const shown = hover || value // preview the hovered rating, otherwise show the chosen one

  return (
    <fieldset disabled={disabled}>
      <legend className="text-sm font-semibold">Your rating</legend>
      <div className="mt-2 flex items-center gap-3" onMouseLeave={() => setHover(0)}>
        <div className="flex">
          {[1, 2, 3, 4, 5].map((star) => (
            <label key={star} onMouseEnter={() => setHover(star)} className="cursor-pointer p-0.5 has-[:focus-visible]:rounded has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-[#137a59]">
              <input
                type="radio"
                name="rating"
                value={star}
                checked={value === star}
                onChange={() => onChange(star)}
                className="sr-only"
              />
              <span aria-hidden="true" className={`block text-4xl leading-none transition-colors ${star <= shown ? 'text-[#f2a900]' : 'text-[#c9d6d2]'}`}>★</span>
              <span className="sr-only">{star} star{star === 1 ? '' : 's'}: {labels[star]}</span>
            </label>
          ))}
        </div>
        <span aria-live="polite" className="text-sm font-medium text-[#526d65]">{shown ? labels[shown] : 'Choose 1 to 5 stars'}</span>
      </div>
    </fieldset>
  )
}

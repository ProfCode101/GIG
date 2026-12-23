/** Five stars, filled up to the rating (rounded to the nearest whole star). */
export function Stars({ rating, className = 'text-sm' }: { rating: number | null; className?: string }) {
  const filled = Math.round(rating ?? 0)
  return (
    <span aria-hidden="true" className={`tracking-[0.15em] ${className}`}>
      <span className="text-[#03332b]">{'★'.repeat(filled)}</span>
      <span className="text-[#c9d6d2]">{'★'.repeat(5 - filled)}</span>
    </span>
  )
}

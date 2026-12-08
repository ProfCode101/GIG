type SaveStatusProps = {
  message: string
  tone?: 'success' | 'error'
}

/** Announces the result of a save next to the form's submit button. */
export function SaveStatus({ message, tone = 'success' }: SaveStatusProps) {
  return (
    <p role="status" className={`text-sm ${tone === 'error' ? 'text-red-700' : 'text-[#12684f]'}`}>
      {message && (tone === 'success' ? `✓ ${message}` : message)}
    </p>
  )
}
